import argparse
import json
import math
import pathlib
import re
import threading
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

import outreach
from leadgen import letters, mail, registry, web

DATA = pathlib.Path(__file__).resolve().parent.parent / "leadgen-data"
COMPANIES = DATA / "companies.jsonl"
ENRICHED = DATA / "enriched.jsonl"
WEBSITES = DATA / "websites.json"
LETTERS = DATA / "letters"
ROWS = DATA / "rows"
HEADCOUNT_LABELS = {"02": "3 à 5 salariés", "03": "6 à 9 salariés", "11": "10 à 19 salariés", "12": "20 à 49 salariés"}
PERSONAL_EMAIL_SOURCES = {"found on site", "bar directory", "verified by smtp"}
PAGE_TEXT_BUDGET = 4500
SOURCE_TABS = ("Clients", "Lawyers")
SOURCE_PRIORITIES = ("3", "2", "1")
WRITE_LOCK = threading.Lock()


def read_jsonl(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def append_jsonl(path, record):
    with WRITE_LOCK:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")


def taken_in_outreach(config):
    rows = outreach.load_rows(config["sheet_csv_url"]).values()
    names = {row[outreach.COMPANY].strip().lower() for row in rows}
    sirens = set(re.findall(r"SIREN (\d{9})", " ".join(row.get("Details", "") for row in rows)))
    return names, sirens


def collect_from_sheet(arguments):
    config = outreach.load_config()
    taken_names, taken_sirens = taken_in_outreach(config)
    known = {company["siren"] for company in read_jsonl(COMPANIES)}
    sheet_id = re.search(r"/d/([^/]+)", config["sheet_csv_url"]).group(1)
    candidates = []
    for tab in SOURCE_TABS:
        url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?" + urllib.parse.urlencode({"tqx": "out:csv", "headers": 1, "sheet": tab})
        for row in outreach.load_rows(url, required=(outreach.COMPANY, "SIREN", "Sector", "Priority (0-3)")).values():
            siren = re.sub(r"\D", "", row["SIREN"]).zfill(9)
            fresh = siren not in known and siren not in taken_sirens and row[outreach.COMPANY].strip().lower() not in taken_names
            if row["Priority (0-3)"].strip() in SOURCE_PRIORITIES and siren != "000000000" and fresh:
                candidates.append((SOURCE_PRIORITIES.index(row["Priority (0-3)"].strip()), siren, row["Sector"].strip()))
    added = 0
    for _, siren, sector in sorted(candidates, key=lambda candidate: candidate[0]):
        if added >= arguments.count:
            break
        if siren in known:
            continue
        known.add(siren)
        entry = registry.search_by_siren(siren)
        if entry.get("siren") != siren:
            print(f"{siren}: not found in the registry", flush=True)
            continue
        append_jsonl(COMPANIES, registry.company_from_entry(entry, sector))
        added += 1
    left = len({siren for _, siren, _ in candidates} - known)
    print(f"{added} companies from {' and '.join(SOURCE_TABS)}, {left} left there.")


def collect_listed(arguments):
    taken_names, taken_sirens = taken_in_outreach(outreach.load_config())
    known = {company["siren"] for company in read_jsonl(COMPANIES)}
    added = 0
    for siren in re.findall(r"\b\d{9}\b", pathlib.Path(arguments.sirens).read_text(encoding="utf-8")):
        if siren in known or siren in taken_sirens:
            print(f"{siren}: already collected or in the outreach sheet", flush=True)
            continue
        entry = registry.search_by_siren(siren)
        if entry.get("siren") != siren:
            print(f"{siren}: not found in the registry", flush=True)
            continue
        company = registry.company_from_entry(entry, arguments.segment)
        if {company["name"].strip().lower(), company["full_name"].strip().lower()} & taken_names:
            print(f"{siren} {company['name']}: already in the outreach sheet", flush=True)
            continue
        append_jsonl(COMPANIES, dict(company, pitch=arguments.pitch))
        known.add(siren)
        added += 1
    print(f"{added} companies from {arguments.sirens}.")


def collect_companies(arguments):
    if arguments.from_sheet:
        collect_from_sheet(arguments)
        return
    if arguments.sirens:
        collect_listed(arguments)
        return
    collected = read_jsonl(COMPANIES)
    known = {company["siren"] for company in collected}
    taken_names, taken_sirens = taken_in_outreach(outreach.load_config()) if outreach.CONFIG_PATH.exists() else (set(), set())
    per_segment = math.ceil(arguments.count / len(registry.SEGMENTS))
    for segment, naf_codes in registry.SEGMENTS.items():
        have = sum(1 for company in collected if company["segment"] == segment)
        page, total_pages = 1, 1
        while have < per_segment and page <= min(total_pages, 400):
            results, total_pages = registry.search_page(naf_codes, page)
            for entry in results:
                names = {(entry.get("nom_complet") or "").strip().lower(), (entry.get("nom_raison_sociale") or "").strip().lower()}
                if entry["siren"] in known or entry["siren"] in taken_sirens or names & taken_names:
                    continue
                append_jsonl(COMPANIES, registry.company_from_entry(entry, segment))
                known.add(entry["siren"])
                have += 1
                if have >= per_segment:
                    break
            page += 1
        print(f"{segment}: {have} companies", flush=True)


def chosen_email(record):
    found = record.get("email") or {}
    if found.get("email"):
        return found["email"], found["how"]
    if found.get("generic"):
        return found["generic"], "generic address on site"
    return "", ""


def has_facts(facts):
    return any(page["paragraphs"] or page["description"] for page in facts.get("pages", {}).values())


def enrich_company(company, known_url):
    record = {"siren": company["siren"], "company": company}
    site = {"url": known_url, "evidence": "websites.json", "how": "websites.json"} if known_url else web.find_website(company)
    if not site:
        return dict(record, usable=False, reason="no website")
    facts = web.crawl_company(site["url"])
    phones = facts["phones"]
    mobiles = [number for number in phones if web.is_mobile(number)]
    landlines = [number for number in phones if not web.is_mobile(number)]
    record.update(
        website=site,
        facts=facts,
        email=mail.find_director_email(company, web.bare_host(site["url"]), facts["emails"]),
        phone=landlines[0] if landlines else (phones[0] if phones else ""),
        mobile=mobiles[0] if mobiles else "",
    )
    return with_usability(record)


def with_usability(record):
    if not has_facts(record["facts"]) and not record["company"].get("pitch"):
        return dict(record, usable=False, reason="no facts on the website")
    if not chosen_email(record)[0] and not record["mobile"]:
        return dict(record, usable=False, reason="no email and no mobile")
    return dict(record, usable=True, reason="")


def verify(arguments):
    if not mail.port_25_open():
        print("Port 25 is closed on this network. Run verify where it is open: the office Orange network or a VPS.")
        return
    records = read_jsonl(ENRICHED)
    waiting = [index for index, record in enumerate(records) if (record.get("email") or {}).get("how") == "unverified (port 25 closed)"]

    def recheck(index):
        record = records[index]
        found = mail.find_director_email(record["company"], web.bare_host(record["website"]["url"]), record["facts"]["emails"])
        return index, with_usability(dict(record, email=found))

    with ThreadPoolExecutor(4) as pool:
        for index, record in pool.map(recheck, waiting):
            records[index] = record
    ENRICHED.write_text("".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records), encoding="utf-8")
    print(f"Rechecked {len(waiting)} addresses, {sum(record['usable'] for record in records)} usable companies.")


def check(arguments):
    records = {record["siren"]: record for record in read_jsonl(ENRICHED)}
    found_problems = False
    for letter in json.loads(pathlib.Path(arguments.file).read_text(encoding="utf-8")):
        record = records.get(letter.get("siren"))
        if record is None:
            print(f"{letter.get('siren')}: unknown siren")
            found_problems = True
            continue
        if letter.get("skip"):
            continue
        for problem in letters.problems_of(letter, bool(record.get("mobile"))):
            print(f"{letter['siren']} {record['company']['name']}: {problem}")
            found_problems = True
    if not found_problems:
        print("no problems")


def enrich(arguments):
    websites = json.loads(WEBSITES.read_text(encoding="utf-8")) if WEBSITES.exists() else {}
    done = [record for record in read_jsonl(ENRICHED) if not (record["reason"] == "no website" and websites.get(record["siren"]))]
    ENRICHED.parent.mkdir(parents=True, exist_ok=True)
    ENRICHED.write_text("".join(json.dumps(record, ensure_ascii=False) + "\n" for record in done), encoding="utf-8")
    finished = {record["siren"] for record in done}
    usable = 0
    todo = [company for company in read_jsonl(COMPANIES) if company["siren"] not in finished]
    chunk = arguments.workers * 4
    with ThreadPoolExecutor(arguments.workers) as pool:
        for start in range(0, len(todo), chunk):
            if usable >= arguments.target:
                break
            part = todo[start:start + chunk]
            for record in pool.map(enrich_company, part, [websites.get(company["siren"]) for company in part]):
                append_jsonl(ENRICHED, record)
                usable += record["usable"]
            print(f"enriched {len(finished) + start + chunk}, usable {usable}", flush=True)
    print(f"Done: {usable} usable companies.")


def missing_websites(arguments):
    websites = json.loads(WEBSITES.read_text(encoding="utf-8")) if WEBSITES.exists() else {}
    missing = []
    for record in read_jsonl(ENRICHED):
        company = record["company"]
        if record["reason"] == "no website" and not websites.get(record["siren"]):
            missing.append({
                "siren": company["siren"],
                "name": company["full_name"] or company["name"],
                "brands": company["brands"],
                "address": company["address"],
                "directors": [f"{person['first_names'].split()[0]} {person['last_name']}" for person in company["people"]],
            })
    print(json.dumps(missing, ensure_ascii=False, indent=1))


def trimmed_pages(facts):
    pages, budget = [], PAGE_TEXT_BUDGET
    for url, page in facts["pages"].items():
        texts = [page["title"], page["description"]] + page["headings"] + page["paragraphs"]
        kept = []
        for text in texts:
            if text and budget > 0 and text not in kept:
                kept.append(text[:budget])
                budget -= len(text)
        if kept:
            pages.append({"url": url, "text": kept})
    return pages


def recipient_of(record):
    found = record.get("email") or {}
    return found.get("person") or (found.get("people") or [""])[0]


def letter_input(record):
    company = record["company"]
    return {
        "siren": company["siren"],
        "registry_name": company["full_name"] or company["name"],
        "brands": company["brands"],
        "city": company["city"],
        "segment": company["segment"],
        "naf": company["naf"],
        "employees": HEADCOUNT_LABELS.get(company["headcount"], ""),
        "created": (company.get("created") or "")[:4],
        "finances": company["finances"],
        "directors": [f"{person['first_names'].split()[0]} {person['last_name']} ({person['role']})" for person in company["people"]],
        "recipient": recipient_of(record),
        "website": record["website"]["url"],
        "pages": trimmed_pages(record["facts"]),
        "needs_whatsapp": bool(record.get("mobile")),
        "pitch": company.get("pitch", ""),
    }


def batch_numbers():
    return sorted(int(match.group(1)) for path in LETTERS.glob("batch-*.json") if (match := re.fullmatch(r"batch-(\d+)\.json", path.name)))


def make_batches(arguments):
    LETTERS.mkdir(parents=True, exist_ok=True)
    batched = set()
    for number in batch_numbers():
        batched |= {item["siren"] for item in json.loads((LETTERS / f"batch-{number:03d}.json").read_text(encoding="utf-8"))}
    waiting = [record for record in read_jsonl(ENRICHED) if record["usable"] and record["siren"] not in batched]
    next_number = (batch_numbers() or [0])[-1] + 1
    for start in range(0, len(waiting), arguments.size):
        items = [letter_input(record) for record in waiting[start:start + arguments.size]]
        path = LETTERS / f"batch-{next_number:03d}.json"
        path.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{path.name}: {len(items)} companies")
        next_number += 1


def spaced_phone(number):
    return " ".join(number[index:index + 2] for index in range(0, len(number), 2))


def sheet_row(record, letter):
    company = record["company"]
    email, how = chosen_email(record)
    sources = [record["website"]["url"]]
    if how == "bar directory":
        sources.append(mail.LILLE_BAR_URL)
    row = {
        "Company": company["full_name"] or company["name"],
        "City": company["city"],
        "Dept": company["department"],
        "Segment": company["segment"],
        "Registry director": recipient_of(record),
        "Website": record["website"]["url"],
        "Generic email": email,
        "Phone": spaced_phone(record.get("phone", "")),
        "Confidence": "high" if how in PERSONAL_EMAIL_SOURCES else "medium",
        "LinkedIn note (FR)": letter["linkedin_note"].strip(),
        "Email subject (FR)": letter["email_subject"].strip(),
        "Email body template": letters.email_template(letter["email_paragraphs"], how in ("found on site", "generic address on site")),
        "Details": f"Hook: {letter.get('hook', '').strip()} / Email: {how or 'none'} / SIREN {company['siren']}",
        "Sources": "; ".join(sources),
        "Mobile": spaced_phone(record.get("mobile", "")),
    }
    if record.get("mobile"):
        row["WhatsApp (FR)"] = letters.whatsapp_text(letter["whatsapp"])
    return row


def make_rows(arguments):
    ROWS.mkdir(parents=True, exist_ok=True)
    records = {record["siren"]: record for record in read_jsonl(ENRICHED)}
    inputs = {}
    for number in batch_numbers():
        for item in json.loads((LETTERS / f"batch-{number:03d}.json").read_text(encoding="utf-8")):
            inputs[item["siren"]] = item
    retry = []
    for number in batch_numbers():
        output = LETTERS / f"batch-{number:03d}.out.json"
        target = ROWS / f"rows-{number:03d}.json"
        if not output.exists() or target.exists() or (ROWS / f"rows-{number:03d}.json.added").exists():
            continue
        rows, skipped = [], []
        for letter in json.loads(output.read_text(encoding="utf-8")):
            record = records.get(letter.get("siren"))
            if not record:
                continue
            if letter.get("skip"):
                skipped.append(f"{record['company']['name']}: {letter['skip']}")
                continue
            problems = letters.problems_of(letter, bool(record.get("mobile")))
            if problems:
                retry.append(dict(inputs[record["siren"]], previous_letter=letter, problems=problems))
            else:
                rows.append(sheet_row(record, letter))
        target.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{target.name}: {len(rows)} rows, {len(skipped)} skipped by the writer" + "".join(f"\n  skipped {line}" for line in skipped))
    if retry:
        path = LETTERS / f"batch-{(batch_numbers() or [0])[-1] + 1:03d}.json"
        path.write_text(json.dumps(retry, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{path.name}: {len(retry)} letters to rewrite")


def status(arguments):
    enriched = read_jsonl(ENRICHED)
    reasons = {}
    for record in enriched:
        if not record["usable"]:
            reasons[record["reason"]] = reasons.get(record["reason"], 0) + 1
    hows = {}
    for record in enriched:
        if record["usable"]:
            how = chosen_email(record)[1] or "mobile only"
            hows[how] = hows.get(how, 0) + 1
    print(f"companies {len(read_jsonl(COMPANIES))}, enriched {len(enriched)}, usable {sum(r['usable'] for r in enriched)}")
    print("not usable:", reasons)
    print("email source:", hows)
    print("with mobile:", sum(1 for record in enriched if record.get("mobile")))


def main():
    parser = argparse.ArgumentParser(prog="python3 -m leadgen", description="Find French companies, their facts, emails and phones")
    commands = parser.add_subparsers(dest="command", required=True)
    companies = commands.add_parser("companies", help="collect companies from the public registry")
    companies.add_argument("--count", type=int, default=3000)
    companies.add_argument("--from-sheet", action="store_true", help="take them from the Clients and Lawyers tabs, Priority 3 to 1, instead of the registry")
    companies.add_argument("--sirens", help="take the SIRENs listed in this file instead, for a campaign, with --segment and --pitch")
    companies.add_argument("--segment", default="", help="with --sirens: the segment written in the sheet")
    companies.add_argument("--pitch", default="", help="with --sirens: what the letters must say instead of the usual offer")
    companies.set_defaults(handler=collect_companies)
    enriching = commands.add_parser("enrich", help="find website, facts, director email and phones")
    enriching.add_argument("--target", type=int, default=1000)
    enriching.add_argument("--workers", type=int, default=8)
    enriching.set_defaults(handler=enrich)
    batches = commands.add_parser("batches", help="write letter batches for the /letters skill")
    batches.add_argument("--size", type=int, default=20)
    batches.set_defaults(handler=make_batches)
    commands.add_parser("missing-websites", help="list companies with no website found, to look up by hand").set_defaults(handler=missing_websites)
    commands.add_parser("verify", help="check the guessed addresses over SMTP where port 25 is open").set_defaults(handler=verify)
    checking = commands.add_parser("check", help="print the problems of a letters output file")
    checking.add_argument("file")
    checking.set_defaults(handler=check)
    commands.add_parser("rows", help="check the letters and write sheet rows").set_defaults(handler=make_rows)
    commands.add_parser("status", help="show counts").set_defaults(handler=status)
    arguments = parser.parse_args()
    arguments.handler(arguments)


if __name__ == "__main__":
    main()
