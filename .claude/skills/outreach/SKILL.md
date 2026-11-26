---
name: outreach
description: Runs the full outreach for a range of rows of the Swiftwater outreach sheet. Finds missing company emails on official websites through the browser and writes them into the sheet, sends the emails with outreach.py, then follows up accepted LinkedIn connections, messages company pages, invites their owners or directors, updates the sheet and ends with a short report. Runs only when the user types /outreach with a first and a last row.
argument-hint: "[first-row] [last-row]"
arguments: [first, last]
disable-model-invocation: true
---

# Outreach run for sheet rows $first to $last

Work in the repository folder, where `outreach.py` and `config.json` are. This run needs the Claude in Chrome browser tools. If they are not available, stop and tell the user to start Claude Code with `claude --chrome` or to run `/chrome`.

## Rules

- Contact only the companies of rows $first to $last, plus the follow-ups of step 3.1.
- Private messages only to 1st-degree connections. The only other message allowed is the company-page message of step 3.2.
- Never like, follow, endorse or comment. Never open Premium or InMail.
- On a login page or a captcha, ask the user to handle it.
- Never print `client_secret`, `refresh_token` or `sheet_secret`.

## 0. Prepare

- `$first` and `$last` must be whole numbers with 2 ≤ `$first` ≤ `$last`, at most 20 rows. Otherwise stop and say why.
- Read only the two fields you need, without printing the file: `python3 -c 'import json; c = json.load(open("config.json")); print(c["name"]); print(c["sheet_csv_url"])'`. `name` is the sender.
- Download the sheet with `curl -sL "<sheet_csv_url>"` and parse it with Python's `csv` module (cells contain line breaks). Row numbers are sheet rows: the header is row 1. Stop if one of these columns is missing: Company, Sender, Status, Generic email, Website, Company LinkedIn (found), LinkedIn note (FR), Email body (FR, ready to paste).
- Browser link to the sheet: `sheet_csv_url` with `/export?format=csv&gid=` replaced by `/edit#gid=`. If the link has another form, ask the user for the sheet's edit link.
- To edit a cell in the browser: click the Name box (left of the formula bar), type the address of the Company cell of that row, press Enter and check it shows the expected company. Then type the address of the target cell the same way (column letter from the header row), type the value, press Enter. Change nothing else.
- Skip rows with an empty Company. A row is **yours** if Sender is empty or equals `name` (any case). Skip every step for other rows and report "taken by <owner>".

## 1. Find missing emails (browser)

For each of your rows whose Generic email contains no email address and whose Status is not Email sent, Both sent, Replied or Not interested:

- Open the Website cell if it is filled. Otherwise search Google for "<Company> <City>" and take the company's own website, not a directory (Pappers, societe.com, PagesJaunes, LinkedIn).
- Look for an address written on the site: home page, contact page, mentions légales. Prefer a generic address on the company's own domain (contact@, info@, commercial@).
- Never guess or build an address. Spend at most about 3 minutes or 6 pages per company, then skip it and report "email not found".
- Write exactly one address, as plain text, into the row's Generic email cell.
- When all rows are done, wait 30 seconds, download the CSV again and check that each new address is in the right row. Fix a wrong cell. Never write an address twice.

## 2. Send the emails

- Start `python3 -u outreach.py $first $last send > "$TMPDIR/outreach_run.txt" 2>&1` in the background, once. It pauses 40 to 120 seconds between emails (a run can take about 40 minutes) and sets Sender and Status by itself.
- As soon as that file has its first line, or the script has exited, download the CSV again. From now on a row is yours only if Sender equals `name` in this fresh download.
- When the script exits, read the file. On a non-zero exit, report its error message and treat every email as not sent.

## 3. LinkedIn (browser)

Message text for a row = its "Email body (FR, ready to paste)" cell from "Bonjour," down to the line before the signature line (the line that starts with the sender's name followed by ", Swiftwater"). Drop the signature line and everything after it, then add the first name shown on my LinkedIn profile as the last line. If a message or a note is over LinkedIn's limit, cut the least important sentences until it fits. Do not rewrite the rest.

1. **Follow-ups.** If the sheet has no "LinkedIn contact" column, add it after the last column, with that header in row 1. Then, for every row of the sheet that is yours and whose Status is not Replied or Not interested:
   - each person listed in its LinkedIn contact cell,
   - and each recently added connection (My Network > Connections, sorted by recently added) whose current company is that row's company,

   gets that row's message text if they are now a 1st-degree connection and a Messaging search by their name shows no conversation with them.
2. **New invites.** For each of your rows whose Status in the fresh download is not LinkedIn sent, Both sent, Replied or Not interested, while fewer than 10 connection requests have been sent in this run:
   - Company page: open "Company LinkedIn (found)", or search LinkedIn companies by name and city. Accept it only if the name and the city or region match.
   - People: at most 2, whose current position on their profile is at this company, with a title of gérant, président or directeur (général, administratif, financier, commercial, des opérations), most senior first. Skip anyone already connected or with a pending invitation.
   - Company page or person not found: skip the whole row, do not message the page, report why.
   - Otherwise: if the page has a "Message" button, send it the message text. Send each person a connection request with "LinkedIn note (FR)" as the note. If notes are not available, send the request without a note.
3. If LinkedIn shows any warning (weekly limit, unusual activity, verification), stop LinkedIn at once and go to 3.4.
4. **Sheet update**, only after the script has exited: download the CSV again, then for each row of this run set Status like this, and change nothing when no case applies:

   | Email sent this run (script "Sent:" list) | Invite sent this run | Status now | New Status |
   | --- | --- | --- | --- |
   | yes | yes | any | Both sent |
   | yes | no | not Email sent | Email sent |
   | no | yes | Email sent | Both sent |
   | no | yes | Not sent or empty | LinkedIn sent |

   For rows with an invite, also write the invited people into LinkedIn contact as "Name, profile URL" separated by "; ", and the company page URL into Company LinkedIn (found) if it is empty.

## 4. Report

One short table, one line per row: row, company, email found (the address, "already there" or "not found"), email (sent, failed, or skipped with the reason, from the script output), LinkedIn (page message, people invited with their names, or skipped with the reason). Then the follow-ups sent in step 3.1 and the list of sheet cells changed. Nothing else.
