import json
import random
import re
import smtplib
import socket
import string
import threading
import time
import urllib.parse
import urllib.request
from html import unescape

from leadgen.web import ascii_lower, fetch, wait_turn

DNS_OVER_HTTPS = ("https://dns.google/resolve", "https://cloudflare-dns.com/dns-query")
SENDER_HOST = "swiftwaterai.tech"
LILLE_BAR_URL = "https://www.avocats-lille.com/fr/annuaire/tableau/"
BAR_ENTRY_PATTERN = re.compile(r"((?:[A-ZÀ-Þ'\-]{2,} ){1,3})((?:[A-ZÀ-Þ][a-zà-ÿ'\-]+ ){1,3})Case \S+ Serment du \S+ Email : (\S+@\S+)")
GENERIC_LOCALS = {
    "contact", "info", "infos", "accueil", "secretariat", "commercial", "commande", "commandes", "compta", "comptabilite",
    "direction", "administration", "admin", "bonjour", "hello", "rh", "recrutement", "service", "sav", "devis", "dpo",
    "appro", "achat", "achats", "vente", "ventes", "facturation", "logistique", "qualite", "export", "office", "etude",
    "standard", "reception", "cabinet", "magasin", "boutique", "location", "immobilier", "negociation", "gestion", "expedition",
    "support", "communication", "marketing", "noreply", "no-reply", "webmaster", "rgpd", "juridique",
}
SMALL_COMPANY_ORDER = ["first", "first.last", "f.last", "flast", "firstlast", "last", "last.first", "lastf", "first-last"]
MID_COMPANY_ORDER = ["flast", "f.last", "first.last", "first", "firstlast", "last", "last.first", "lastf", "first-last"]
LEGAL_ORDER = ["f.last", "first.last", "flast", "first", "firstlast", "last", "last.first", "lastf", "first-last"]
UNDER_50_EMPLOYEES = {None, "", "NN", "00", "01", "02", "03", "11", "12"}
CANDIDATES_PER_PERSON = 8
SMTP_SLOTS = threading.BoundedSemaphore(2)
MX_INTERVAL_SECONDS = 4
PREFERRED_GENERIC_LOCALS = ["contact", "info", "infos", "accueil", "bonjour", "hello", "secretariat", "direction", "commercial"]
PORT_25_LOCK = threading.Lock()
PORT_25_STATE = {}


def person_from_names(first_words, last_words):
    last_words = re.sub(r"\b(?:EPOUSE|EP\.|EPSE|NEE|VEUVE|VVE)\s+(.+)$", r"(\1)", last_words, flags=re.IGNORECASE)
    birth_names = [ascii_lower(name).replace("'", "").replace(" ", "") for name in re.findall(r"\(([^)]*)\)", last_words) if name.strip()]
    first = ascii_lower(re.sub(r"\([^)]*\)", "", first_words)).replace("'", "").split()
    last = ascii_lower(re.sub(r"\([^)]*\)", "", last_words)).replace("'", "").split()
    if not first or not last:
        return None
    last_names = ["".join(last)]
    if len(last) > 1:
        last_names.append(last[-1])
    for name in list(last_names):
        if "-" in name:
            last_names.append(name.split("-")[0])
    display = f"{first_words.split()[0].title()} {re.sub(r'[(][^)]*[)]', '', last_words).strip().title()}"
    return {"first": first[0], "last_names": list(dict.fromkeys(last_names + birth_names)), "name": display}


def pattern_locals(first, last):
    initial = first[0]
    return {
        "first.last": f"{first}.{last}",
        "f.last": f"{initial}.{last}",
        "flast": f"{initial}{last}",
        "firstlast": f"{first}{last}",
        "last": last,
        "last.first": f"{last}.{first}",
        "first": first,
        "lastf": f"{last}{initial}",
        "first-last": f"{first}-{last}",
    }


def name_forms(word):
    return list(dict.fromkeys([word, word.replace("-", ""), word.replace("-", ".")]))


def matches_person(local, person):
    for first in name_forms(person["first"]):
        for last in person["last_names"]:
            for last_form in name_forms(last):
                if local in pattern_locals(first, last_form).values():
                    return True
    return False


def local_shape(local):
    if local in GENERIC_LOCALS:
        return None
    if re.fullmatch(r"[a-z]{2,}[.][a-z]{2,}", local):
        return "first.last"
    if re.fullmatch(r"[a-z][.][a-z]{2,}", local):
        return "f.last"
    if re.fullmatch(r"[a-z]{3,12}", local):
        return "first"
    return None


def pattern_order(segment, headcount, site_pattern):
    if segment == "Law firms":
        order = list(LEGAL_ORDER)
    elif headcount in UNDER_50_EMPLOYEES:
        order = list(SMALL_COMPANY_ORDER)
    else:
        order = list(MID_COMPANY_ORDER)
    if site_pattern:
        order.remove(site_pattern)
        order.insert(0, site_pattern)
    return order


def person_candidates(person, domain, order):
    candidates = []
    for pattern in order:
        for last in person["last_names"]:
            for first_form in name_forms(person["first"]):
                for last_form in name_forms(last):
                    address = f"{pattern_locals(first_form, last_form)[pattern]}@{domain}"
                    if address not in candidates:
                        candidates.append(address)
    return candidates[:CANDIDATES_PER_PERSON]


def mail_hosts(domain):
    for resolver in DNS_OVER_HTTPS:
        url = f"{resolver}?{urllib.parse.urlencode({'name': domain, 'type': 'MX'})}"
        request = urllib.request.Request(url, headers={"Accept": "application/dns-json"})
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                answer = json.load(response)
        except Exception:
            continue
        records = []
        for record in answer.get("Answer", []):
            if record.get("type") == 15:
                preference, host = record["data"].split()
                records.append((int(preference), host.rstrip(".")))
        return [host for _, host in sorted(records) if host]
    return []


def mail_domain(website_host):
    labels = website_host.split(".")
    while len(labels) >= 2:
        domain = ".".join(labels)
        hosts = mail_hosts(domain)
        if hosts:
            return domain, hosts
        labels = labels[1:]
    return website_host, []


def rcpt_status(code):
    if code in (250, 251):
        return "accepted"
    if 500 <= code < 600:
        return "rejected"
    return "unknown"


def smtp_session(host, domain, addresses, control):
    wait_turn(host, MX_INTERVAL_SECONDS)
    server = smtplib.SMTP(host, 25, timeout=25, local_hostname=SENDER_HOST)
    try:
        server.ehlo()
        server.mail("")
        if control:
            code, _ = server.rcpt(control)
            if rcpt_status(code) != "accepted":
                return "blocked", {}
        code, _ = server.rcpt(f"{''.join(random.choices(string.ascii_lowercase, k=14))}@{domain}")
        mode = "catch-all" if rcpt_status(code) == "accepted" else "strict"
        results = {}
        for address in addresses:
            code, _ = server.rcpt(address)
            results[address] = rcpt_status(code)
            time.sleep(1)
        return mode, results
    finally:
        try:
            server.quit()
        except Exception:
            pass


def port_25_open():
    with PORT_25_LOCK:
        if "open" not in PORT_25_STATE:
            try:
                socket.create_connection(("aspmx.l.google.com", 25), timeout=10).close()
                PORT_25_STATE["open"] = True
            except OSError:
                PORT_25_STATE["open"] = False
        return PORT_25_STATE["open"]


def smtp_verify(hosts, domain, addresses, control):
    if not port_25_open():
        return "port 25 closed", {}
    with SMTP_SLOTS:
        for host in hosts[:2]:
            for _ in range(2):
                try:
                    return smtp_session(host, domain, addresses, control)
                except (OSError, smtplib.SMTPException, socket.timeout):
                    time.sleep(10)
    return "unreachable", {}


def bar_directory_email(person):
    for last in person["last_names"]:
        _, page = fetch(f"{LILLE_BAR_URL}?{urllib.parse.urlencode({'motscles': last.split('-')[0]})}")
        text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", unescape(page)))
        for surname, given_names, address in BAR_ENTRY_PATTERN.findall(text):
            surname_words = ascii_lower(surname).replace("-", " ").split()
            if ascii_lower(given_names).split()[0] == person["first"] and any(part in surname_words for part in last.split("-")):
                return address.lower().rstrip(".")
        time.sleep(1)
    return None


def generic_address(site_emails, domain):
    on_domain = [address for address in site_emails if address.endswith("@" + domain) or address.endswith("." + domain)]
    for local in PREFERRED_GENERIC_LOCALS:
        for address in on_domain:
            if address.split("@")[0] == local:
                return address
    if on_domain:
        return on_domain[0]
    return next((address for address in site_emails if mail_hosts(address.split("@")[1])), "")


def find_director_email(company, website_host, site_emails):
    persons = [person for person in (person_from_names(p["first_names"], p["last_name"]) for p in company["people"]) if person][:2]
    domain, hosts = mail_domain(website_host)
    result = {"domain": domain, "generic": generic_address(site_emails, domain), "people": [person["name"] for person in persons]}
    if not persons:
        return dict(result, how="no director")

    for address in site_emails:
        for person in persons:
            if matches_person(address.split("@")[0], person):
                return dict(result, email=address, person=person["name"], how="found on site")

    if company["segment"] == "Law firms":
        for person in persons:
            address = bar_directory_email(person)
            if address:
                return dict(result, email=address, person=person["name"], how="bar directory")

    domain_emails = [address for address in site_emails if address.endswith("@" + domain)]
    site_pattern = next((shape for shape in (local_shape(address.split("@")[0]) for address in domain_emails) if shape), None)
    order = pattern_order(company["segment"], company.get("headcount"), site_pattern)
    candidates = []
    owners = {}
    for person in persons:
        for address in person_candidates(person, domain, order):
            if address not in owners:
                candidates.append(address)
                owners[address] = person["name"]
    guess = {"email": candidates[0], "person": owners[candidates[0]]}
    if not hosts:
        return dict(result, how="no mail server")

    control = domain_emails[0] if domain_emails else None
    mode, checks = smtp_verify(hosts, domain, candidates, control)
    unknown = [address for address, status in checks.items() if status == "unknown"]
    accepted = [address for address, status in checks.items() if status == "accepted"]
    if mode == "strict" and not accepted and unknown:
        time.sleep(60)
        retry_mode, retry_checks = smtp_verify(hosts, domain, unknown, control)
        if retry_mode == "strict":
            accepted = [address for address, status in retry_checks.items() if status == "accepted"]
    if mode == "strict" and accepted:
        return dict(result, email=accepted[0], person=owners[accepted[0]], how="verified by smtp")
    if mode == "strict":
        return dict(result, how="all candidates rejected")
    if mode == "catch-all":
        return dict(result, how="catch-all guess", **guess)
    return dict(result, how=f"unverified ({mode})", guess=guess["email"], person=guess["person"])
