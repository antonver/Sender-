# Outreach sender

Sends the outreach sheet's emails from your Zoho mailbox, or saves them as Zoho drafts. Needs Python 3.9 or newer, nothing to install.

## Setup (once, 10 minutes)

1. `git clone https://github.com/antonver/Sender-.git` and open the `Sender-` folder.
2. Put the `config.json` that Anton sent you in this folder.
3. In `config.json`, change these fields and nothing else:
   - `name`: your name, exactly as in the Sender dropdown of the sheet: `Anton`, `Bogdan`, `Miguel`, `Nguyen` or `Nikita`.
   - `linkedin_profile`: the link of the LinkedIn profile `/outreach` works from, like `https://www.linkedin.com/in/your-name/`.
   - `client_id`, `client_secret`: your own Zoho keys (step 4).
   - `refresh_token`: leave it empty, step 4 fills it.
4. Create your Zoho API key:
   1. Open https://api-console.zoho.eu, logged in with **your own** Swiftwater Zoho account: the mailbox you will send from.
   2. On **Choose a Client Type**, click **CREATE NOW** under **Self Client**, then **OK**. If you already have clients there, click **Add Client** first.
   3. Tab **Client Secret**: copy **Client ID** into `client_id` and **Client Secret** into `client_secret`.
   4. Tab **Generate Code**:
      - Scope: `ZohoMail.messages.CREATE,ZohoMail.messages.READ,ZohoMail.folders.READ,ZohoMail.accounts.READ` (READ lets `replies` see who answered; nothing is ever sent from it)
      - Time Duration: 10 minutes
      - Scope Description: `outreach`
      - Click **CREATE** (if Zoho asks for an organization, choose Swiftwater) and copy the code.
   5. Within those 10 minutes run `python3 outreach.py auth <code>`. You should see `Saved the refresh token for <your name>`. This is needed only once.
5. Test on one free row: `python3 outreach.py <row> <row> draft`. Your name appears in Sender, and the draft appears in Zoho Mail, folder **Drafts**.

`config.json` holds your personal keys: keep it to yourself, never send it or commit it.

## Run

```
python3 outreach.py 13 20 draft --dry-run   # preview, nothing happens
python3 outreach.py 13 20 draft             # save drafts, you send them from Zoho
python3 outreach.py 13 20 send              # send now, random 40-120 s pause between emails
python3 outreach.py next 30 send             # your first 30 free rows, top to bottom
python3 outreach.py free                     # how many rows are free for you
```

- Row numbers are the ones you see in the sheet. At most 20 rows per run with a range, 30 with `next`. Ctrl+C stops safely.
- **Sender empty**: becomes you. **Sender is someone else**: skipped. **Already emailed**: skipped.
- Rows with no email are listed at the end with website and phone: find the contact yourself.
- After `send`, Status changes to `Email sent` by itself. After `draft`, set Status yourself once you send the drafts from Zoho.

## Claude Code skill: /outreach

One command for the whole outreach of a range of rows: missing emails, emails, LinkedIn, sheet update, report.

### Before the first run

- Claude Code with a Pro, Max, Team or Enterprise plan, signed in with `/login`.
- The Claude in Chrome extension, installed only in the Chrome profile where you are logged in to LinkedIn and to Google (with access to the sheet), and signed in to the same claude.ai account as Claude Code.
- The setup above is done: `config.json` filled, `auth` run once.

### Run

```
cd Sender-
claude --chrome
/outreach 15 20
```

### What it does

1. **Emails**: runs `python3 outreach.py <first> <last> send` in the background.
2. **LinkedIn**, while the emails go out:
   - messages people who accepted an earlier connection request;
   - messages the company page if it has a Message button;
   - sends a connection request with the LinkedIn note to the owner, a director or a partner (associé), at most 2 per company. It finds them on the company page, by the Registry director and partner names, or by a web search for their LinkedIn profile when LinkedIn limits searches;
   - skips the row if it cannot find the person.
3. **Sheet**: after the emails, sets Status (Email sent, LinkedIn sent, Both sent, or No contact when neither an email address nor a LinkedIn contact was found: `next` skips those rows), Company LinkedIn (found), and LinkedIn contact (who was invited; the next run uses it for follow-ups).
4. **Report**: one table, one line per row, plus the follow-ups and the cells it changed.

`/outreach connect 215,218,219` sends only the connection requests for those rows: no emails, follow-ups or page messages.

It does not look for new companies or missing emails: `refill.sh` does that.

### Limits

- At most 30 companies with `next`, 20 rows with a row range, and 20 connection requests per run.
- It stops LinkedIn at once on any warning (weekly limit, unusual activity, verification). The limit on messages to company pages stops only the page messages; connection requests go on.
- It never touches rows taken by someone else in Sender.
- On a login page or a captcha it asks you to handle it.

## Every morning: daily.sh

launchd runs `daily.sh` at 10:00 on weekdays. It needs no Claude sandbox for the scripts, and the emails go out even when Chrome is not connected:

1. `python3 outreach.py free`: when fewer than 30 rows are free, it runs `refill.sh` first.
2. `python3 outreach.py next 30 send`: sends the emails of the first 30 free rows and sets Sender and Status.
3. `/outreach linkedin <those rows>` with Sonnet: LinkedIn only, then the sheet update through the Google Sheets connector. Without a connected browser it skips LinkedIn and says so.
4. `python3 daily_report.py`: reads the Zoho inbox of the last 14 days (it never sends or replies) and writes `report-data/replies.json` (replies, auto-replies and bounces from companies you emailed) and `report-data/history.json` (one line per run).
5. `/report`: sets Status `Replied` on rows with a new reply, then uploads both files to the outreach dashboard, a Claude artifact whose `slug` and `url` are in `report-data/artifact.json`. The dashboard reads the Outreach tab live through the Google Sheets connector each time it is opened.

`python3 outreach.py replies` lists the same replies by hand. Reading needs the READ scopes of the setup step; with an older key it says so.

The log is `~/Library/Logs/swiftwater-outreach.log`.

## New companies: refill.sh

`./refill.sh [companies]` (80 by default, about a third of them become rows):

1. takes the next companies of the Clients and Lawyers tabs, Priority 3, then 2, then 1, never 0, skipping those already in Outreach (`python3 -m leadgen companies --from-sheet`);
2. finds each company's website, facts, emails and phones, and the director's address (`python3 -m leadgen enrich`, see [leadgen/README.md](leadgen/README.md));
3. has Claude look up with WebSearch the websites the script could not guess (`/websites`), then enriches those companies again;
4. checks guessed addresses over SMTP where port 25 is open (`python3 -m leadgen verify`);
5. has Claude write the LinkedIn note, subject, email and WhatsApp text (`/letters`, Opus; `REFILL_MODEL` picks another model). It skips big groups and companies outside the segment;
6. adds the rows (`python3 -m leadgen rows`, `python3 outreach.py add`). A row gets a WhatsApp text only when the site shows a mobile number (06 or 07). Send those by hand from WhatsApp Business, a few a day: WhatsApp bans numbers that send many messages to strangers.

The scripts run in the shell, outside Claude's sandbox: they reach every company website and mail servers on port 25. Data stays in `leadgen-data/`, never committed. `python3 -m leadgen status` shows how many companies passed each step.
