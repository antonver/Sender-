import argparse
import csv
import datetime
import html
import http.client
import io
import json
import pathlib
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

CONFIG_PATH = pathlib.Path(__file__).with_name("config.json")
MAX_ROWS = 20
MAX_NEXT_ROWS = 30
PAUSE_SECONDS = (40, 120)
COMPANY = "Company"
SENDER = "Sender"
STATUS = "Status"
EMAIL = "Generic email"
WEBSITE = "Website"
PHONE = "Phone"
SUBJECT = "Email subject (FR)"
BODY = "Email body (FR, ready to paste)"
TEMPLATE = "Email body template"
ALREADY_EMAILED = {"email sent", "both sent", "replied", "not interested"}
EMAIL_PATTERN = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
ZOHO_SCOPES = "ZohoMail.messages.CREATE,ZohoMail.messages.READ,ZohoMail.folders.READ,ZohoMail.accounts.READ"
SHARED_MAIL_DOMAINS = {
    "gmail.com", "yahoo.fr", "yahoo.com", "hotmail.fr", "hotmail.com", "outlook.fr", "outlook.com", "live.fr", "icloud.com",
    "orange.fr", "wanadoo.fr", "free.fr", "sfr.fr", "laposte.net", "aol.com", "notaires.fr",
}
BOUNCE_SENDER = re.compile(r"mailer-daemon|postmaster", re.IGNORECASE)
BOUNCE_SUBJECT = re.compile(r"undeliver|delivery status|not delivered|returned mail|non remis|échec de (la )?remise", re.IGNORECASE)
AUTO_REPLY_SUBJECT = re.compile(r"automati|absen|out of office|congés|vacances|auto[- ]?reply", re.IGNORECASE)


def load_config():
    if not CONFIG_PATH.exists():
        raise RuntimeError(f"Missing {CONFIG_PATH.name}: copy config.example.json to config.json and fill it in.")
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    if config.get("name", "YOUR_NAME") == "YOUR_NAME":
        raise RuntimeError(f"Put your name in {CONFIG_PATH.name}, field \"name\", exactly as in the Sender column.")
    return config


def request_json(url, payload=None, form=None, token=None):
    headers = {}
    data = None
    if token:
        headers["Authorization"] = f"Zoho-oauthtoken {token}"
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode("utf-8")
    if form is not None:
        data = urllib.parse.urlencode(form).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers=headers)
    problem = None
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            text = response.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        problem = f"HTTP {error.code}"
        try:
            text = error.read().decode("utf-8", "replace")
        except http.client.IncompleteRead as partial:
            text = partial.partial.decode("utf-8", "replace")
    except http.client.IncompleteRead:
        raise RuntimeError(f"The answer from {url} was cut off. Check the connection and try again.")
    except TimeoutError:
        raise RuntimeError(f"No answer from {url} within 30 s. Check the connection and try again.")
    except urllib.error.URLError as error:
        raise RuntimeError(f"Cannot reach {url}: {error.reason}")
    if problem is None:
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            problem = "Unexpected answer"
    if not text.strip() or text.lstrip().startswith("<"):
        detail = "got a web page or nothing instead of data. Wrong URL, or access is not open (the sheet script must be deployed for Anyone)"
    else:
        detail = text[:300]
    raise RuntimeError(f"{problem} from {url}: {detail}")


def load_rows(csv_url, required=(COMPANY, SENDER, STATUS, EMAIL, SUBJECT, BODY)):
    text = None
    for attempt in range(5):
        try:
            with urllib.request.urlopen(csv_url, timeout=60) as response:
                text = response.read().decode("utf-8")
            break
        except (http.client.IncompleteRead, urllib.error.URLError, TimeoutError):
            time.sleep(5)
    if text is None:
        raise RuntimeError("Could not download the sheet five times in a row. Check the connection and try again.")
    if text.lstrip().startswith("<"):
        raise RuntimeError("sheet_csv_url returned a web page, not CSV: set the sheet's link sharing to 'Anyone with the link: Viewer' and check the link.")
    records = list(csv.reader(io.StringIO(text)))
    header = records[0]
    missing = [column for column in required if column not in header]
    if missing:
        raise RuntimeError(f"The sheet has no column(s): {', '.join(missing)}. Check that the link points to the right tab (gid= in sheet_csv_url is the Outreach tab), and that nobody renamed a column.")
    return {number: dict(zip(header, record)) for number, record in enumerate(records[1:], start=2)}


def free_rows(rows, name):
    return [
        number for number, row in rows.items()
        if row[COMPANY].strip() and row[SENDER].strip().lower() in ("", name.strip().lower()) and row[STATUS].strip().lower() in ("", "not sent")
    ]


def pick_rows(rows, numbers, name):
    ready = []
    skipped = []
    no_email = []
    for number in numbers:
        row = rows.get(number)
        if row is None:
            skipped.append((number, "", "row is empty or outside the sheet"))
            continue
        company = row[COMPANY]
        owner = row[SENDER].strip()
        found = EMAIL_PATTERN.search(row[EMAIL])
        if owner and owner.lower() != name.lower():
            skipped.append((number, company, f"taken by {owner}: only {owner} contacts this company. If you agreed to swap, change Sender in the sheet first"))
        elif row[STATUS].strip().lower() in ALREADY_EMAILED:
            skipped.append((number, company, f"status is already '{row[STATUS]}'"))
        elif not found:
            contacts = ", ".join(filter(None, [row.get(WEBSITE, ""), row.get(PHONE, "")])) or "nothing in the sheet"
            no_email.append((number, company, contacts))
        elif not row[SUBJECT].strip() or not (row[BODY].strip() or row.get(TEMPLATE, "").strip()):
            skipped.append((number, company, "subject or message is empty in the sheet"))
        else:
            ready.append((number, company, found.group(0), row))
    return ready, skipped, no_email


def count_free_rows(arguments):
    config = load_config()
    print(len(free_rows(load_rows(config["sheet_csv_url"]), config["name"])))


def zoho_session(config):
    domain = config["zoho_domain"]
    if not config.get("refresh_token"):
        raise RuntimeError("No refresh token yet: run  python3 outreach.py auth <code>")
    answer = request_json(
        f"https://accounts.{domain}/oauth/v2/token",
        form={
            "grant_type": "refresh_token",
            "client_id": config["client_id"],
            "client_secret": config["client_secret"],
            "refresh_token": config["refresh_token"],
        },
    )
    if "access_token" not in answer:
        raise RuntimeError(f"Zoho refused the refresh token: {answer}")
    token = answer["access_token"]
    account = request_json(f"https://mail.{domain}/api/accounts", token=token)["data"][0]
    return f"https://mail.{domain}/api/accounts/{account['accountId']}", token, account


def site_host(url):
    return urllib.parse.urlparse(url.strip()).netloc.lower().split(":")[0].removeprefix("www.")


def inbox_messages(base, token, days):
    try:
        folders = request_json(f"{base}/folders", token=token)["data"]
    except RuntimeError as error:
        if "INVALID_OAUTHSCOPE" in str(error):
            raise RuntimeError(f"Your Zoho key can send but not read mail: run  python3 outreach.py auth <code>  with a code made for {ZOHO_SCOPES}") from error
        raise
    inbox = next((folder for folder in folders if folder.get("folderType") == "Inbox"), None)
    if inbox is None:
        raise RuntimeError("Zoho returned no Inbox folder.")
    since = (time.time() - days * 86400) * 1000
    messages = []
    start = 1
    while True:
        page = request_json(f"{base}/messages/view?{urllib.parse.urlencode({'folderId': inbox['folderId'], 'start': start, 'limit': 200})}", token=token)["data"]
        messages += [message for message in page if int(message.get("receivedTime", 0)) >= since]
        if len(page) < 200 or int(page[-1].get("receivedTime", 0)) < since:
            return messages
        start += 200


def find_replies(config, rows, days):
    base, token, _ = zoho_session(config)
    name = config["name"].strip().lower()
    emailed = {number: row for number, row in rows.items() if row[SENDER].strip().lower() == name and row[STATUS].strip().lower() in ALREADY_EMAILED}
    by_address = {}
    by_domain = {}
    for number, row in emailed.items():
        for address in EMAIL_PATTERN.findall(row[EMAIL].lower()):
            by_address[address] = number
            by_domain.setdefault(address.split("@")[1], number)
        by_domain.setdefault(site_host(row.get(WEBSITE, "")), number)
    for shared in SHARED_MAIL_DOMAINS | {""}:
        by_domain.pop(shared, None)

    found = []
    for message in inbox_messages(base, token, days):
        sender = (message.get("fromAddress") or "").strip().lower()
        subject = html.unescape(message.get("subject") or "")
        summary = html.unescape(message.get("summary") or "")
        if BOUNCE_SENDER.search(sender) or BOUNCE_SUBJECT.search(subject):
            kind = "bounce"
            number = next((by_address[address] for address in EMAIL_PATTERN.findall(summary.lower()) if address in by_address), None)
        else:
            kind = "auto-reply" if AUTO_REPLY_SUBJECT.search(subject) else "reply"
            number = by_address.get(sender) or by_domain.get(sender.split("@")[-1])
        if number is None:
            continue
        received = datetime.datetime.fromtimestamp(int(message["receivedTime"]) / 1000, datetime.timezone.utc)
        found.append({
            "row": number,
            "company": emailed[number][COMPANY].strip(),
            "kind": kind,
            "from": sender,
            "subject": subject.strip(),
            "summary": " ".join(summary.split())[:400],
            "received": received.isoformat(timespec="minutes"),
            "status": emailed[number][STATUS].strip(),
        })
    return found


def show_replies(arguments):
    config = load_config()
    found = find_replies(config, load_rows(config["sheet_csv_url"]), arguments.days)
    if arguments.json:
        print(json.dumps(found, ensure_ascii=False, indent=1))
        return
    for item in found:
        print(f"  row {item['row']}  {item['company']}  [{item['kind']}]  {item['received']}  {item['from']}: {item['subject']}")
    print(f"Done: {sum(item['kind'] == 'reply' for item in found)} replies, {sum(item['kind'] == 'auto-reply' for item in found)} auto-replies, {sum(item['kind'] == 'bounce' for item in found)} bounces in the last {arguments.days} days.")


def authorize(arguments):
    config = load_config()
    answer = request_json(
        f"https://accounts.{config['zoho_domain']}/oauth/v2/token",
        form={
            "grant_type": "authorization_code",
            "client_id": config["client_id"],
            "client_secret": config["client_secret"],
            "code": arguments.code,
        },
    )
    if "refresh_token" not in answer:
        raise RuntimeError(f"Zoho refused the code: {answer}. Generate a new one, it expires in a few minutes.")
    config["refresh_token"] = answer["refresh_token"]
    CONFIG_PATH.write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved the refresh token for {config['name']}. You can send emails now.")


def add_rows(arguments):
    config = load_config()
    if not config.get("sheet_script_url") or not config.get("sheet_secret"):
        raise RuntimeError("Fill sheet_script_url and sheet_secret in config.json (ask Anton): the script needs them to add rows.")
    new_rows = json.loads(pathlib.Path(arguments.file).read_text(encoding="utf-8"))
    added = 0
    for values in new_rows:
        answer = request_json(
            config["sheet_script_url"],
            payload={"secret": config["sheet_secret"], "action": "append", "values": values},
        )
        if answer.get("ok"):
            added += 1
            print(f"  row {answer['row']}  {values.get(COMPANY, '')}: added")
        else:
            print(f"  {values.get(COMPANY, '')}: NOT added ({answer.get('error', answer)})")
    print(f"Done: {added} added, {len(new_rows) - added} not added.")


def send_emails(arguments):
    if arguments.count is None:
        count = arguments.last - arguments.first + 1
        if count < 1:
            raise RuntimeError("The first row must not be after the last row.")
        if count > MAX_ROWS:
            raise RuntimeError(f"At most {MAX_ROWS} rows per run, you asked for {count}.")
    elif not 1 <= arguments.count <= MAX_NEXT_ROWS:
        raise RuntimeError(f"next takes 1 to {MAX_NEXT_ROWS} rows, you asked for {arguments.count}.")
    config = load_config()
    rows = load_rows(config["sheet_csv_url"])
    if arguments.count is None:
        numbers = range(arguments.first, arguments.last + 1)
    else:
        numbers = free_rows(rows, config["name"])[: arguments.count]
        print(f"Rows of this run: {','.join(str(number) for number in numbers)}")
    ready, skipped, no_email = pick_rows(rows, numbers, config["name"])
    sending = arguments.mode == "send"
    label = "sent" if sending else "drafted"
    sent = []
    failed = []

    if arguments.dry_run:
        for number, company, address, row in ready:
            owner_note = "" if row[SENDER].strip() else ", Sender would be set to you"
            print(f"  row {number}  {company}  ->  {address}  [{row[SUBJECT].strip()}]  (dry run{owner_note})")
    elif ready or no_email:
        if not config.get("sheet_script_url") or not config.get("sheet_secret"):
            raise RuntimeError("Fill sheet_script_url and sheet_secret in config.json (ask Anton): the script needs them to write Sender and Status.")
        if ready:
            base, token, account = zoho_session(config)

        owners = {}
        for number, company in [(item[0], item[1]) for item in ready + no_email]:
            try:
                answer = request_json(
                    config["sheet_script_url"],
                    payload={"secret": config["sheet_secret"], "action": "claim", "row": number, "company": company, "name": config["name"]},
                )
            except RuntimeError as error:
                answer = {"ok": False, "error": str(error)}
            if answer.get("ok"):
                owners[number] = answer["owner"]
            else:
                skipped.append((number, company, answer.get("error", str(answer))))
        ready = [item for item in ready if item[0] in owners]
        no_email = [item for item in no_email if item[0] in owners]

        if ready:
            low, high = PAUSE_SECONDS
            if sending:
                print(f"Sending {len(ready)} emails from {account['primaryEmailAddress']}, random pause of {low}-{high} s between them. Ctrl+C stops.")
            else:
                print(f"Creating {len(ready)} drafts in {account['primaryEmailAddress']}")
            try:
                for index, (number, company, address, row) in enumerate(ready):
                    if index and sending:
                        pause = random.randint(low, high)
                        print(f"  waiting {pause} s")
                        time.sleep(pause)
                    template = row.get(TEMPLATE, "")
                    body = template.replace("{SENDER}", owners[number]) if "{SENDER}" in template else row[BODY]
                    try:
                        result = request_json(
                            f"{base}/messages",
                            payload={
                                "fromAddress": account["primaryEmailAddress"],
                                "toAddress": address,
                                "subject": row[SUBJECT].strip(),
                                "content": body.strip(),
                                "mailFormat": "plaintext",
                                **({} if sending else {"mode": "draft"}),
                            },
                            token=token,
                        )
                    except RuntimeError as error:
                        failed.append((number, company, str(error)))
                        print(f"  row {number}  {company}: FAILED")
                        continue
                    status = result.get("status", {})
                    if status.get("code") != 200:
                        failed.append((number, company, str(status)))
                        print(f"  row {number}  {company}: FAILED")
                        continue
                    note = "Sender is you, send the draft from Zoho, then set Status"
                    if sending:
                        try:
                            marked = request_json(
                                config["sheet_script_url"],
                                payload={"secret": config["sheet_secret"], "action": "mark_sent", "row": number, "company": company, "name": config["name"]},
                            )
                        except RuntimeError as error:
                            marked = {"ok": False, "error": str(error)}
                        if marked.get("ok"):
                            note = f"Status set to '{marked['status']}'"
                        else:
                            note = f"Status NOT updated ({marked.get('error', marked)}), set it by hand"
                    sent.append((number, company, address, note))
                    print(f"  row {number}  {company}  ->  {address}: {label}")
            except KeyboardInterrupt:
                print(f"\nStopped. Rows not listed as {label} below were not emailed.")

    print()
    if sent:
        print("Sent:" if sending else "Drafted:")
        for number, company, address, note in sent:
            print(f"  row {number}  {company}  ->  {address}  ({note})")
    if failed:
        print("Failed:")
        for number, company, reason in failed:
            print(f"  row {number}  {company}: {reason}")
    if skipped:
        print("Skipped:")
        for number, company, reason in skipped:
            print(f"  row {number}  {company}: {reason}")
    if no_email:
        heading = "No email in the sheet, find it yourself"
        print(f"{heading} (dry run, Sender unchanged):" if arguments.dry_run else f"{heading} (Sender is you now):")
        for number, company, contacts in no_email:
            print(f"  row {number}  {company}  ({contacts})")
    print(f"Done: {len(sent)} {label}, {len(failed)} failed, {len(skipped)} skipped, {len(no_email)} without email.")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "auth":
        parser = argparse.ArgumentParser(prog="outreach.py auth", description="Save your Zoho refresh token in config.json.")
        parser.add_argument("code", help="Grant code generated in the Zoho API console (Self Client)")
        command, arguments = authorize, parser.parse_args(sys.argv[2:])
    elif len(sys.argv) > 1 and sys.argv[1] == "free":
        parser = argparse.ArgumentParser(prog="outreach.py free", description="Print how many rows are free for you: Sender empty or you, Status empty or Not sent.")
        command, arguments = count_free_rows, parser.parse_args(sys.argv[2:])
    elif len(sys.argv) > 1 and sys.argv[1] == "next":
        parser = argparse.ArgumentParser(prog="outreach.py next", description=f"Send or draft the emails of your first free rows, at most {MAX_NEXT_ROWS}.")
        parser.add_argument("count", type=int, help="How many free rows to take, top to bottom")
        parser.add_argument("mode", choices=["send", "draft"], help="send: send now with random pauses; draft: save to Zoho Drafts")
        parser.add_argument("--dry-run", action="store_true", help="Show what would happen without calling Zoho or changing the sheet")
        command, arguments = send_emails, parser.parse_args(sys.argv[2:])
    elif len(sys.argv) > 1 and sys.argv[1] == "replies":
        parser = argparse.ArgumentParser(prog="outreach.py replies", description="List replies, auto-replies and bounces in your Zoho inbox from companies you emailed. Reads only, never sends.")
        parser.add_argument("--days", type=int, default=14, help="How many days back to read the inbox")
        parser.add_argument("--json", action="store_true", help="Print JSON instead of lines")
        command, arguments = show_replies, parser.parse_args(sys.argv[2:])
    elif len(sys.argv) > 1 and sys.argv[1] == "add":
        parser = argparse.ArgumentParser(prog="outreach.py add", description="Append new companies to the outreach sheet.")
        parser.add_argument("file", help="JSON file: a list of objects whose keys are the sheet's column names")
        command, arguments = add_rows, parser.parse_args(sys.argv[2:])
    else:
        parser = argparse.ArgumentParser(description=f"Send or draft the sheet's emails for a range of at most {MAX_ROWS} rows.")
        parser.add_argument("first", type=int, help="First sheet row, as numbered in Google Sheets")
        parser.add_argument("last", type=int, help="Last sheet row, included")
        parser.add_argument("mode", choices=["send", "draft"], help="send: send now with random pauses; draft: save to Zoho Drafts")
        parser.add_argument("--dry-run", action="store_true", help="Show what would happen without calling Zoho or changing the sheet")
        parser.set_defaults(count=None)
        command, arguments = send_emails, parser.parse_args()
    try:
        command(arguments)
    except RuntimeError as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
