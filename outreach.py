import argparse
import csv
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
PAUSE_SECONDS = (40, 120)
COMPANY = "Company"
SENDER = "Sender"
STATUS = "Status"
EMAIL = "Generic email"
WEBSITE = "Website"
PHONE = "Phone"
SUBJECT = "Email subject (FR)"
BODY = "Email body (FR, ready to paste)"
ALREADY_EMAILED = {"email sent", "both sent", "replied", "not interested"}
EMAIL_PATTERN = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def load_config():
    if not CONFIG_PATH.exists():
        raise RuntimeError(f"Missing {CONFIG_PATH.name}: copy config.example.json to config.json and fill it in.")
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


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
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"HTTP {error.code} from {url}: {error.read().decode('utf-8', 'replace')}")
    except urllib.error.URLError as error:
        raise RuntimeError(f"Cannot reach {url}: {error.reason}")


def load_rows(csv_url):
    text = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(csv_url, timeout=30) as response:
                text = response.read().decode("utf-8")
            break
        except http.client.IncompleteRead:
            time.sleep(2)
    if text is None:
        raise RuntimeError("Could not download the sheet three times in a row. Check the connection and try again.")
    records = list(csv.reader(io.StringIO(text)))
    header = records[0]
    missing = [column for column in (COMPANY, SENDER, STATUS, EMAIL, SUBJECT, BODY) if column not in header]
    if missing:
        raise RuntimeError(f"The sheet has no column(s): {', '.join(missing)}")
    return {number: dict(zip(header, record)) for number, record in enumerate(records[1:], start=2)}


def pick_rows(rows, first, last, name):
    ready = []
    skipped = []
    no_email = []
    for number in range(first, last + 1):
        row = rows.get(number)
        if row is None:
            skipped.append((number, "", "row is empty or outside the sheet"))
            continue
        company = row[COMPANY]
        owner = row[SENDER].strip()
        found = EMAIL_PATTERN.search(row[EMAIL])
        if owner.lower() != name.lower():
            reason = "no owner yet, put your name in Sender first" if not owner else f"taken by {owner}"
            skipped.append((number, company, reason))
        elif row[STATUS].strip().lower() in ALREADY_EMAILED:
            skipped.append((number, company, f"status is already '{row[STATUS]}'"))
        elif not found:
            contacts = ", ".join(filter(None, [row.get(WEBSITE, ""), row.get(PHONE, "")])) or "nothing in the sheet"
            no_email.append((number, company, contacts))
        elif not row[SUBJECT].strip() or not row[BODY].strip():
            skipped.append((number, company, "subject or message is empty"))
        else:
            ready.append((number, company, found.group(0), row[SUBJECT].strip(), row[BODY].strip()))
    return ready, skipped, no_email


def authorize(arguments):
    config = load_config()
    sender = config["senders"].get(arguments.name)
    if sender is None:
        raise RuntimeError(f"No '{arguments.name}' in senders of {CONFIG_PATH.name}")
    answer = request_json(
        f"https://accounts.{config['zoho_domain']}/oauth/v2/token",
        form={
            "grant_type": "authorization_code",
            "client_id": sender["client_id"],
            "client_secret": sender["client_secret"],
            "code": arguments.code,
        },
    )
    if "refresh_token" not in answer:
        raise RuntimeError(f"Zoho refused the code: {answer}. Generate a new one, it expires in a few minutes.")
    sender["refresh_token"] = answer["refresh_token"]
    CONFIG_PATH.write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved the refresh token for {arguments.name}. You can send emails now.")


def send_emails(arguments):
    count = arguments.last - arguments.first + 1
    if count < 1:
        raise RuntimeError("The first row must not be after the last row.")
    if count > MAX_ROWS:
        raise RuntimeError(f"At most {MAX_ROWS} rows per run, you asked for {count}.")
    config = load_config()
    rows = load_rows(config["sheet_csv_url"])
    ready, skipped, no_email = pick_rows(rows, arguments.first, arguments.last, arguments.name)
    sending = arguments.mode == "send"
    label = "sent" if sending else "drafted"
    sent = []
    failed = []

    if arguments.dry_run:
        for number, company, address, subject, _ in ready:
            print(f"  row {number}  {company}  ->  {address}  [{subject}]  (dry run, nothing done)")
    elif ready:
        sender = config["senders"].get(arguments.name)
        if not sender or not sender.get("refresh_token"):
            raise RuntimeError(f"No refresh token for '{arguments.name}': run  python3 outreach.py auth {arguments.name} <code>")
        domain = config["zoho_domain"]
        answer = request_json(
            f"https://accounts.{domain}/oauth/v2/token",
            form={
                "grant_type": "refresh_token",
                "client_id": sender["client_id"],
                "client_secret": sender["client_secret"],
                "refresh_token": sender["refresh_token"],
            },
        )
        if "access_token" not in answer:
            raise RuntimeError(f"Zoho refused the refresh token: {answer}")
        token = answer["access_token"]
        account = request_json(f"https://mail.{domain}/api/accounts", token=token)["data"][0]
        low, high = PAUSE_SECONDS
        if sending:
            print(f"Sending {len(ready)} emails from {account['primaryEmailAddress']}, random pause of {low}-{high} s between them. Ctrl+C stops.")
        else:
            print(f"Creating {len(ready)} drafts in {account['primaryEmailAddress']}")
        try:
            for index, (number, company, address, subject, body) in enumerate(ready):
                if index and sending:
                    pause = random.randint(low, high)
                    print(f"  waiting {pause} s")
                    time.sleep(pause)
                try:
                    result = request_json(
                        f"https://mail.{domain}/api/accounts/{account['accountId']}/messages",
                        payload={
                            "fromAddress": account["primaryEmailAddress"],
                            "toAddress": address,
                            "subject": subject,
                            "content": body,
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
                if status.get("code") == 200:
                    sent.append((number, company, address))
                    print(f"  row {number}  {company}  ->  {address}: {label}")
                else:
                    failed.append((number, company, str(status)))
                    print(f"  row {number}  {company}: FAILED")
        except KeyboardInterrupt:
            print(f"\nStopped. Rows not listed as {label} below were not touched.")

    print()
    if sent:
        if sending:
            print("Sent (set Status to 'Email sent' in the sheet):")
        else:
            print("Drafted (send them from Zoho, then set Status in the sheet):")
        for number, company, address in sent:
            print(f"  row {number}  {company}  ->  {address}")
    if failed:
        print("Failed:")
        for number, company, reason in failed:
            print(f"  row {number}  {company}: {reason}")
    if skipped:
        print("Skipped:")
        for number, company, reason in skipped:
            print(f"  row {number}  {company}: {reason}")
    if no_email:
        print("No email in the sheet, find it yourself:")
        for number, company, contacts in no_email:
            print(f"  row {number}  {company}  ({contacts})")
    print(f"Done: {len(sent)} {label}, {len(failed)} failed, {len(skipped)} skipped, {len(no_email)} without email.")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "auth":
        parser = argparse.ArgumentParser(prog="outreach.py auth", description="Save a Zoho refresh token for one sender.")
        parser.add_argument("name", help="Sender name as written in config.json, e.g. Miguel")
        parser.add_argument("code", help="Grant code generated in the Zoho API console (Self Client)")
        command, arguments = authorize, parser.parse_args(sys.argv[2:])
    else:
        parser = argparse.ArgumentParser(description=f"Send or draft the sheet's emails for a range of at most {MAX_ROWS} rows.")
        parser.add_argument("first", type=int, help="First sheet row, as numbered in Google Sheets")
        parser.add_argument("last", type=int, help="Last sheet row, included")
        parser.add_argument("name", help="Your name, as in the Sender column and in config.json")
        parser.add_argument("mode", choices=["send", "draft"], help="send: send now with random pauses; draft: save to Zoho Drafts")
        parser.add_argument("--dry-run", action="store_true", help="Show what would happen without calling Zoho")
        command, arguments = send_emails, parser.parse_args()
    try:
        command(arguments)
    except RuntimeError as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
