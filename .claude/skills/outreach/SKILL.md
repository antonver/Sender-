---
name: outreach
description: Sends the outreach for rows of the Swiftwater outreach sheet, either a given range or the next free rows: sends the emails with outreach.py, then follows up accepted LinkedIn connections, messages company pages, invites their owners or directors, updates the sheet and ends with a short report. New companies, their emails and their texts come from refill.sh, which daily.sh runs when fewer than 30 rows are free, not from this skill. Runs only when the user types /outreach with a first and a last row, or with next and a count, or when daily.sh types it with linkedin and the rows whose emails it already sent, or with connect and rows that should only get LinkedIn connection requests.
argument-hint: "[first-row] [last-row] | next [count] | linkedin [rows] | connect [rows]"
arguments: [first, last]
disable-model-invocation: true
---

# Outreach run: $first $last

Work in the repository folder, where `outreach.py` and `config.json` are. LinkedIn needs the Claude in Chrome browser tools. If they are not available, do every step except LinkedIn (step 2 up to its sheet update 2.4) and report "no browser: LinkedIn skipped, start Claude Code with `claude --chrome` or run `/chrome`".

## Rules

- Contact only the companies of the rows of this run, plus the follow-ups of step 2.1.
- Private messages only to 1st-degree connections. The only other message allowed is the company-page message of step 2.2.
- Never like, follow, endorse or comment. Never open Premium or InMail.
- On a login page or a captcha, ask the user to handle it. When nobody can answer (a scheduled run), skip that part and report it.
- Never print `client_secret`, `refresh_token` or `sheet_secret`.

## Browser

Before the first browser step, pick the browser yourself and do not ask: the user allows it. Take the connected browsers in the listed order; when several are connected, call `select_browser` with the deviceId of the one you try. In each, open `https://www.linkedin.com/in/me/`. Keep the first browser where it opens the profile `linkedin_profile` from step 0 (compare the part of the address after `/in/`). A browser that does not respond, shows a LinkedIn login page or another profile: go to the next one. If none fits, skip step 2 and report "no browser logged in to the LinkedIn profile of config.json".

## 0. Prepare

- Read only the three fields you need, without printing the file: `python3 -c 'import json; c = json.load(open("config.json")); print(c["name"]); print(c["sheet_csv_url"]); print(c.get("linkedin_profile", ""))'`. `name` is the sender, `linkedin_profile` is the LinkedIn account to use.
- Download the sheet with `curl -sL "<sheet_csv_url>"` and parse it with Python's `csv` module (cells contain line breaks). Row numbers are sheet rows: the header is row 1. Stop if one of these columns is missing: Company, Sender, Status, Generic email, Website, Company LinkedIn (found), LinkedIn note (FR), Email body (FR, ready to paste).
- To edit cells, use the Google Sheets connector when this session has it: the spreadsheet id is the part of `sheet_csv_url` between `/d/` and the next `/`, the tab is Outreach. First read the Company cell of the row and check it shows the expected company, then write only the target cells (column letter from the header row). Change nothing else.
- Without the connector, edit in the browser. Sheet link: `sheet_csv_url` with `/export?format=csv&gid=` replaced by `/edit#gid=`. Click the Name box (left of the formula bar), type the address of the Company cell of that row, press Enter and check it shows the expected company. Then type the address of the target cell the same way, type the value, press Enter.
- When neither works, list the cell changes of step 2.4 in the report instead.
- A row is **yours** if Sender is empty or equals `name` (any case). A row is **free** if it is yours, Company is not empty and Status is "Not sent" or empty.
- Pick the rows of this run:
  - `$first` and `$last` are whole numbers: the rows `$first` to `$last`, with 2 ≤ `$first` ≤ `$last` and at most 20 rows. Skip rows with an empty Company. Skip every step for rows taken by someone else and report "taken by <owner>".
  - `$first` is `next`: `$last` is the count N, from 1 to 30. Take the first N free rows, top to bottom. If fewer than N free rows exist, take the ones there are and report "only K free rows left: run ./refill.sh".
  - `$first` is `linkedin`: `$last` is a comma-separated list of at most 30 rows whose emails `daily.sh` already sent with `outreach.py next`. These are the rows of this run. Skip step 1.
  - `$first` is `connect`: `$last` is a comma-separated list of at most 30 rows. These are the rows of this run. Do only the connection requests of step 2.2, the sheet update 2.4 and the report: no emails, no follow-ups, no page messages.
  - Anything else: stop and say how to call the skill.
- From here on, "first" and "last" mean the first and the last row of this run.

## 1. Send the emails

Skip this step when `$first` is `linkedin` or `connect`. A block that fails does not stop step 2.

- Split the rows of this run into blocks: a block is a stretch of consecutive rows with no row of yours outside this run inside it (rows taken by someone else may sit inside), and it spans at most 20 rows. The script sends to every row of its range that has an address and no email yet, so it must never get a range wider than a block.
- Start one shell command in the background, once, that runs the script for every block, one after another: `{ python3 -u outreach.py <a> <b> send; echo "exit $?"; python3 -u outreach.py <c> <d> send; echo "exit $?"; } > "$TMPDIR/outreach_run.txt" 2>&1`. The script pauses 40 to 120 seconds between emails (30 rows can take over an hour) and sets Sender and Status by itself. It skips rows taken by someone else and rows already emailed.
- As soon as that file has its first line, or the command has exited, download the CSV again. From now on a row is yours only if Sender equals `name` in this fresh download.
- When the command exits, read the file. For a block whose exit is not 0, report its error message and treat that block's emails as not sent.

## 2. LinkedIn (browser)

Message text for a row: write it fresh for each message, never copy the "Email body" cell, whose older texts retell the company. French, vouvoiement, at most 600 characters: "Bonjour" and the person's first name, one sentence on who we are, the idea as `.claude/skills/letters/SKILL.md` defines it (one agent doing one concrete task for one role there, picked from the row's Segment and Company, and its Website when those say too little), one sentence that our prices are very low because our company is not registered yet, one soft question for a 15-minute call, then the first name shown on my LinkedIn profile as the last line. Never retell what the company does, sells, where it works or when it was founded. For a row whose Segment is a campaign (such as Würth group), the idea is the one of its email. If a note is over LinkedIn's limit, cut the least important sentences until it fits.

1. **Follow-ups.** Skip with `connect`. If the sheet has no "LinkedIn contact" column, add it after the last column, with that header in row 1. Then, for every row of the sheet that is yours and whose Status is not Replied or Not interested:
   - each person listed in its LinkedIn contact cell,
   - and each recently added connection (My Network > Connections, sorted by recently added) whose current company is that row's company,

   gets that row's message text if they are now a 1st-degree connection and a Messaging search by their name shows no conversation with them.
2. **New invites.** Go through every one of your rows of this run in order, without skipping rows that look less promising, while fewer than 20 connection requests have been sent in this run. Take a row when its Status in the fresh download is not LinkedIn sent, Both sent, Replied or Not interested:
   - Company page: open "Company LinkedIn (found)", or search LinkedIn companies by name and city. Accept it only if the name and the city or region match. A row without a page still goes on to People.
   - People: at most 2, whose current position on their profile is at this company, with a title of gérant, président, directeur (général, administratif, financier, commercial, des opérations), associé (avocat associé included), notaire, commissaire de justice or huissier de justice, most senior first. Skip anyone already connected or with a pending invitation. Look for them these ways, in order, and go on to the next way when one finds nobody or LinkedIn limits it (a Premium offer for more searches, blurred or empty results):
     1. the People tab of the company page;
     2. a LinkedIn people search for the "Registry director" and for each partner named in Company, with the city;
     3. a web search such as `site:linkedin.com/in "<Registry director>" <city>` or `site:linkedin.com/in "<company>" <title>`, then open the profile it finds.

     Without a company page, accept a person only if their current position names this company, or if they are the Registry director or a partner named in Company and their profile shows a matching title in the same city.
   - No person found: skip the whole row, do not message the page, report why.
   - Otherwise: if the page has a "Message" button and the run is not `connect`, send it the message text. Send each person a connection request with "LinkedIn note (FR)" as the note. If notes are not available, send the request without a note.
3. If LinkedIn says the limit for starting new conversations with pages is reached, stop sending page messages for the rest of the run and go on with the connection requests. A limit on searches is not a warning: find people the other ways of 2.2. On any other warning (weekly invitation limit, unusual activity, verification), stop LinkedIn at once and go to 2.4.
4. **Sheet update**, after the send command of step 1 has exited when step 1 ran: download the CSV again, then for each row of this run set Status like this, and change nothing when no case applies:

   | Email sent this run (script "Sent:" list) | Invite sent this run | Status now | New Status |
   | --- | --- | --- | --- |
   | yes | yes | any | Both sent |
   | yes | no | not Email sent | Email sent |
   | no | yes | Email sent | Both sent |
   | no | yes | Not sent, No contact or empty | LinkedIn sent |

   For rows with an invite, also write the invited people into LinkedIn contact as "Name, profile URL" separated by "; ", and the company page URL into Company LinkedIn (found) if it is empty.

   Set Status to No contact for each row of this run that still has no email address, whose Status is Not sent or empty, and that step 2.2 skipped because no person was found. Never for a row skipped for another reason (invite limit, LinkedIn warning, captcha, no browser): the next run tries it again. `next` does not pick No contact rows; a run with explicit rows still does them.

## 3. Report

One short table, one line per row: row, company, email (sent, failed, or skipped with the reason, from the script output; with `linkedin`, from the Status column), LinkedIn (page message, people invited with their names, or skipped with the reason). Then the follow-ups sent in step 2.1 and the list of sheet cells changed. Nothing else.

Also write `report-data/linkedin.json` for the daily report: `{"date": "<today, YYYY-MM-DD>", "invites": [{"row": <row>, "name": "<person>"}], "followups": [{"row": <row>, "name": "<person>"}], "page_messages": <count>}`, with empty lists when nothing was sent. If the file already has today's date, add this run's invites, follow-ups and page messages to what it holds instead of replacing them.
