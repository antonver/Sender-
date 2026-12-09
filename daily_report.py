import argparse
import datetime
import json
import pathlib
import re

import outreach

DATA = pathlib.Path(__file__).resolve().parent / "report-data"
HISTORY = DATA / "history.json"
REPLIES = DATA / "replies.json"
LINKEDIN = DATA / "linkedin.json"
SENT_LINE = re.compile(r"^  row \d+ .*: sent$", re.MULTILINE)
FAILED_LINE = re.compile(r"^  row \d+ .*: FAILED$", re.MULTILINE)
CLOSED_STATUSES = {"replied", "not interested"}


def main():
    parser = argparse.ArgumentParser(description="Add this run to report-data/history.json and list the replies of the last days in report-data/replies.json. Reads mail, never sends.")
    parser.add_argument("--emails", help="Output of  outreach.py next <count> send  for this run")
    parser.add_argument("--days", type=int, default=14, help="How many days back to read the inbox")
    arguments = parser.parse_args()

    config = outreach.load_config()
    rows = outreach.load_rows(config["sheet_csv_url"])
    now = datetime.datetime.now().astimezone()
    today = now.date().isoformat()
    problem = ""
    try:
        replies = outreach.find_replies(config, rows, arguments.days)
    except RuntimeError as error:
        problem = str(error)
        replies = json.loads(REPLIES.read_text(encoding="utf-8"))["rows"] if REPLIES.exists() else []
    for item in replies:
        item["new"] = item["kind"] == "reply" and rows.get(item["row"], {}).get(outreach.STATUS, "").strip().lower() not in CLOSED_STATUSES

    emails_path = pathlib.Path(arguments.emails) if arguments.emails else None
    emails = emails_path.read_text(encoding="utf-8") if emails_path and emails_path.exists() else ""
    linkedin = json.loads(LINKEDIN.read_text(encoding="utf-8")) if LINKEDIN.exists() else {}
    if linkedin.get("date") != today:
        linkedin = {}
    record = {
        "date": today,
        "time": now.strftime("%H:%M"),
        "emails": len(SENT_LINE.findall(emails)),
        "failed": len(FAILED_LINE.findall(emails)),
        "invites": len(linkedin.get("invites", [])),
        "followups": len(linkedin.get("followups", [])),
        "replies": sum(item["new"] for item in replies),
        "bounces": sum(item["kind"] == "bounce" for item in replies),
        "free": len(outreach.free_rows(rows, config["name"])),
    }
    history = json.loads(HISTORY.read_text(encoding="utf-8"))["rows"] if HISTORY.exists() else []
    history.append(record)

    DATA.mkdir(exist_ok=True)
    HISTORY.write_text(json.dumps({"rows": history}, ensure_ascii=False, indent=1), encoding="utf-8")
    meta = [{"label": "Inbox read at", "value": now.isoformat(timespec="minutes")}, {"label": "Days read", "value": str(arguments.days)}]
    if problem:
        meta.append({"label": "Inbox not read", "value": problem})
    REPLIES.write_text(json.dumps({"rows": replies, "meta": meta}, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"Run: {record['emails']} emails, {record['failed']} failed, {record['invites']} invites, {record['followups']} follow-ups, {record['free']} free rows left.")
    if problem:
        print(f"Inbox not read: {problem}")
    for item in replies:
        if item["new"]:
            print(f"  new reply: row {item['row']}  {item['company']}  {item['received']}  {item['from']}: {item['subject']}")
    print(f"Done: {record['replies']} new replies, {record['bounces']} bounces in the last {arguments.days} days.")


if __name__ == "__main__":
    main()
