---
name: outreach
description: Runs the full outreach for rows of the Swiftwater outreach sheet, either a given range or the next free rows. Adds new companies from the Clients and Lawyers tabs when free rows run out, finds missing company emails on official websites through the browser and writes them into the sheet, sends the emails with outreach.py, then follows up accepted LinkedIn connections, messages company pages, invites their owners or directors, updates the sheet and ends with a short report. Runs only when the user types /outreach with a first and a last row, or with next and a count.
argument-hint: "[first-row] [last-row] | next [count]"
arguments: [first, last]
disable-model-invocation: true
---

# Outreach run: $first $last

Work in the repository folder, where `outreach.py` and `config.json` are. This run needs the Claude in Chrome browser tools. If they are not available, stop and tell the user to start Claude Code with `claude --chrome` or to run `/chrome`.

## Rules

- Contact only the companies of the rows of this run, plus the follow-ups of step 3.1.
- Private messages only to 1st-degree connections. The only other message allowed is the company-page message of step 3.2.
- Never like, follow, endorse or comment. Never open Premium or InMail.
- On a login page or a captcha, ask the user to handle it. When nobody can answer (a scheduled run), skip that part and report it.
- Never print `client_secret`, `refresh_token` or `sheet_secret`.

## Browser

Before the first browser step, pick the browser yourself and do not ask: the user allows it. Take the connected browsers in the listed order; when several are connected, call `select_browser` with the deviceId of the one you try. In each, open `https://www.linkedin.com/in/me/`. Keep the first browser where it opens the profile `linkedin_profile` from step 0 (compare the part of the address after `/in/`). A browser that does not respond, shows a LinkedIn login page or another profile: go to the next one. If none fits, keep the first browser that responded for steps 0.1 and 1, skip step 3 and report "no browser logged in to the LinkedIn profile of config.json".

## 0. Prepare

- Read only the three fields you need, without printing the file: `python3 -c 'import json; c = json.load(open("config.json")); print(c["name"]); print(c["sheet_csv_url"]); print(c.get("linkedin_profile", ""))'`. `name` is the sender, `linkedin_profile` is the LinkedIn account to use.
- Download the sheet with `curl -sL "<sheet_csv_url>"` and parse it with Python's `csv` module (cells contain line breaks). Row numbers are sheet rows: the header is row 1. Stop if one of these columns is missing: Company, Sender, Status, Generic email, Website, Company LinkedIn (found), LinkedIn note (FR), Email body (FR, ready to paste).
- Browser link to the sheet: `sheet_csv_url` with `/export?format=csv&gid=` replaced by `/edit#gid=`. If the link has another form, ask the user for the sheet's edit link.
- To edit a cell in the browser: click the Name box (left of the formula bar), type the address of the Company cell of that row, press Enter and check it shows the expected company. Then type the address of the target cell the same way (column letter from the header row), type the value, press Enter. Change nothing else.
- A row is **yours** if Sender is empty or equals `name` (any case). A row is **free** if it is yours, Company is not empty and Status is "Not sent" or empty.
- Pick the rows of this run:
  - `$first` and `$last` are whole numbers: the rows `$first` to `$last`, with 2 ≤ `$first` ≤ `$last` and at most 20 rows. Skip rows with an empty Company. Skip every step for rows taken by someone else and report "taken by <owner>".
  - `$first` is `next`: `$last` is the count N, from 1 to 30. Take the first N free rows, top to bottom. If fewer than N free rows exist, do step 0.1 first, then pick again.
  - Anything else: stop and say how to call the skill.
- From here on, "first" and "last" mean the first and the last row of this run.

### 0.1 Not enough free rows: add companies

- Open `https://docs.google.com/spreadsheets/d/<id>/htmlview` (the id is in `sheet_csv_url`) and read the gid of the tabs named "Clients" and "Lawyers". Download both with the same CSV link and that gid.
- Candidates: take them alternately, one from Clients, one from Lawyers, then the next from Clients, and so on, each tab top to bottom. Skip a company already in the outreach tab (same name, any case) and any row with something in its Status column.
- For each candidate, until you have the missing number plus 2: spend at most about 4 minutes in the browser. Find the company's own website, one concrete fact from it (products, customers, region, history), an email written on the site if any (in the order of step 1), the phone and the company's LinkedIn page. No website or no fact: skip the candidate.
- Write its texts in French, in the same form as the existing rows (read the LinkedIn note, the subject and the Email body template of two existing rows first):
  - LinkedIn note: at most 280 characters, first person plural, we are recent graduates building an AI company for small businesses, we looked at the company, we would like to send a short proposal, at most one question mark.
  - Email subject: 2 to 5 words, lowercase, about a detail of this company.
  - Email body template: "Bonjour," then 3 or 4 short paragraphs (we are recent graduates building an AI company for SMEs and look for first clients with useful projects only; one or two facts about the company from open sources; one or two probable problems written as assumptions, such as client data pasted into free AI tools, repetitive office work, information spread across mail and files; our company is not registered yet, so our prices are very low; we sign any document drafted by their lawyers and will register the company if the project motivates them; one soft question for a 15-minute call), 110 to 175 words. Then these lines exactly:
    `{SENDER}, Swiftwater, 07 45 09 72 24`
    `Notre site web: https://swiftwaterai.tech`
    `Notre LinkedIn: https://www.linkedin.com/company/swiftwaterai`
    and the source line: "Adresse trouvée sur votre site. Pour ne plus recevoir de message de ma part, répondez STOP." if the email is from the site, otherwise "Coordonnées trouvées dans des sources publiques. Pour ne plus recevoir de message de ma part, répondez STOP."
  - Only facts you saw. No dash characters, no bold, no lists, no invented numbers, no references or past clients. Law firms: the offer is for the firm itself, stress professional secrecy, offer no legal service.
- Save the new rows as a JSON list in `$TMPDIR/new_rows.json`, keys = column names of the outreach tab: Company, City, Dept, Segment, Registry director, Website, Generic email, Phone, Company LinkedIn (found), Confidence, LinkedIn note (FR), Email subject (FR), Email body template, Details, Sources. Segment: the Sector of the source row, or "Law firms" for Lawyers.
- Run `python3 outreach.py add "$TMPDIR/new_rows.json"`. If it reports an unknown action, the sheet script is old: report "update the sheet script (sheet_webapp.gs)" and go on with the free rows you have. Then download the CSV again.

## 1. Find missing emails (browser)

For each of your rows of this run whose Generic email contains no email address and whose Status is not Email sent, Both sent, Replied or Not interested:

- Open the Website cell if it is filled. Otherwise search Google for "<Company> <City>" and take the company's own website, not a directory (Pappers, societe.com, PagesJaunes, LinkedIn).
- Look for an address written on the site: home page, team or about page, contact page, mentions légales. First look for the personal address of the head of the company: the person in Registry director, or the gérant, président or directeur général named on the site. Only if the site shows none, take a generic address on the company's own domain (contact@, info@, commercial@), and only then any other address of the company.
- Never guess or build an address. Spend at most about 3 minutes or 6 pages per company, then skip it and report "email not found".
- Write exactly one address, as plain text, into the row's Generic email cell.
- When all rows are done, wait 30 seconds, download the CSV again and check that each new address is in the right row. Fix a wrong cell. Never write an address twice.

## 2. Send the emails

- Split the rows of this run into blocks: a block is a stretch of consecutive rows with no row of yours outside this run inside it (rows taken by someone else may sit inside), and it spans at most 20 rows. The script sends to every row of its range that has an address and no email yet, so it must never get a range wider than a block.
- Start one shell command in the background, once, that runs the script for every block, one after another: `{ python3 -u outreach.py <a> <b> send; echo "exit $?"; python3 -u outreach.py <c> <d> send; echo "exit $?"; } > "$TMPDIR/outreach_run.txt" 2>&1`. The script pauses 40 to 120 seconds between emails (30 rows can take over an hour) and sets Sender and Status by itself. It skips rows taken by someone else and rows already emailed.
- As soon as that file has its first line, or the command has exited, download the CSV again. From now on a row is yours only if Sender equals `name` in this fresh download.
- When the command exits, read the file. For a block whose exit is not 0, report its error message and treat that block's emails as not sent.

## 3. LinkedIn (browser)

Message text for a row = its "Email body (FR, ready to paste)" cell from "Bonjour," down to the line before the signature line (the line that starts with the sender's name followed by ", Swiftwater"). Drop the signature line and everything after it, then add the first name shown on my LinkedIn profile as the last line. If a message or a note is over LinkedIn's limit, cut the least important sentences until it fits. Do not rewrite the rest.

1. **Follow-ups.** If the sheet has no "LinkedIn contact" column, add it after the last column, with that header in row 1. Then, for every row of the sheet that is yours and whose Status is not Replied or Not interested:
   - each person listed in its LinkedIn contact cell,
   - and each recently added connection (My Network > Connections, sorted by recently added) whose current company is that row's company,

   gets that row's message text if they are now a 1st-degree connection and a Messaging search by their name shows no conversation with them.
2. **New invites.** For each of your rows of this run whose Status in the fresh download is not LinkedIn sent, Both sent, Replied or Not interested, while fewer than 20 connection requests have been sent in this run:
   - Company page: open "Company LinkedIn (found)", or search LinkedIn companies by name and city. Accept it only if the name and the city or region match.
   - People: at most 2, whose current position on their profile is at this company, with a title of gérant, président or directeur (général, administratif, financier, commercial, des opérations), most senior first. Skip anyone already connected or with a pending invitation.
   - Company page or person not found: skip the whole row, do not message the page, report why.
   - Otherwise: if the page has a "Message" button, send it the message text. Send each person a connection request with "LinkedIn note (FR)" as the note. If notes are not available, send the request without a note.
3. If LinkedIn says the limit for starting new conversations with pages is reached, stop sending page messages for the rest of the run and go on with the connection requests. On any other warning (weekly invitation limit, unusual activity, verification), stop LinkedIn at once and go to 3.4.
4. **Sheet update**, only after the send command of step 2 has exited: download the CSV again, then for each row of this run set Status like this, and change nothing when no case applies:

   | Email sent this run (script "Sent:" list) | Invite sent this run | Status now | New Status |
   | --- | --- | --- | --- |
   | yes | yes | any | Both sent |
   | yes | no | not Email sent | Email sent |
   | no | yes | Email sent | Both sent |
   | no | yes | Not sent, No contact or empty | LinkedIn sent |

   For rows with an invite, also write the invited people into LinkedIn contact as "Name, profile URL" separated by "; ", and the company page URL into Company LinkedIn (found) if it is empty.

   Set Status to No contact for each row of this run that still has no email address, whose Status is Not sent or empty, and that step 3.2 skipped because the company page or the person was not found. Never for a row skipped for another reason (invite limit, LinkedIn warning, captcha, no browser): the next run tries it again. `next` does not pick No contact rows; a run with explicit rows still does them.

## 4. Report

One short table, one line per row: row, company, email found (the address, "already there" or "not found"), email (sent, failed, or skipped with the reason, from the script output), LinkedIn (page message, people invited with their names, or skipped with the reason). Then the rows added in step 0.1, the follow-ups sent in step 3.1 and the list of sheet cells changed. Nothing else.
