---
name: report
description: After the daily run, marks new replies in the Outreach sheet and refreshes the outreach dashboard with report-data/history.json and report-data/replies.json. Runs only when the user or daily.sh types /report.
disable-model-invocation: true
---

# Daily report

Work in the repository folder. Never ask anything: nobody can answer. Never send, reply to or forward an email, and never write to a company or a person: this skill only records what happened.

1. **Replies.** Read `report-data/replies.json`. `daily.sh` has already written it with `daily_report.py`: never run that script yourself, each run adds a record to the history. For each item with `"kind": "reply"` and `"new": true`, update its row of the Outreach tab with the Google Sheets connector. The spreadsheet id is the part of `sheet_csv_url` between `/d/` and the next `/`; read only that field: `python3 -c 'import json; print(json.load(open("config.json"))["sheet_csv_url"])'`. Read the row's Company cell first and check it is the item's company, then set Status to `Replied` and `Replied?` to the date part of `received`. Change nothing else. Without the connector, list those rows in the report instead.
2. **Dashboard.** `report-data/artifact.json` holds `{"slug", "url"}` of the outreach dashboard.
   - Upload `report-data/history.json` and `report-data/replies.json` to that slug with the artifacts tool `upload_asset`.
   - For `datasets/history` and `datasets/replies`: `db_get` the document for its version, then `db_write` one `update` op with that `ifVersion`, setting `source.url` to the new file's url and `updated` to `{"at": "<output of date -Iseconds>", "by": "daily.sh"}`. Change nothing else in them.
   - If a tool is missing or refuses, say so in the report and stop.
3. **Report**, a few lines: new replies marked (row, company), auto-replies and bounces from `replies.json`, a line if its `meta` says the inbox was not read, and the dashboard `url`.
