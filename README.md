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
      - Scope: `ZohoMail.messages.CREATE,ZohoMail.accounts.READ`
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
```

- Row numbers are the ones you see in the sheet. At most 20 rows per run. Ctrl+C stops safely.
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

1. **Missing emails**: for your rows without an email, it looks on the company's own website (home, contact, mentions légales) and writes the address into Generic email. At most about 3 minutes per company, then it skips. It never guesses an address.
2. **Emails**: runs `python3 outreach.py <first> <last> send` in the background.
3. **LinkedIn**, while the emails go out:
   - messages people who accepted an earlier connection request;
   - messages the company page if it has a Message button;
   - sends a connection request with the LinkedIn note to the owner or director (at most 2 per company);
   - skips the row if it cannot find the company or the person.
4. **Sheet**: after the emails, sets Status (Email sent, LinkedIn sent, Both sent, or No contact when neither an email address nor a LinkedIn contact was found: `next` skips those rows), Company LinkedIn (found), and LinkedIn contact (who was invited; the next run uses it for follow-ups).
5. **Report**: one table, one line per row, plus the follow-ups and the cells it changed.

### Limits

- At most 30 companies with `next`, 20 rows with a row range, and 20 connection requests per run.
- It stops LinkedIn at once on any warning (weekly limit, unusual activity, verification). The limit on messages to company pages stops only the page messages; connection requests go on.
- It never touches rows taken by someone else in Sender.
- On a login page or a captcha it asks you to handle it.
