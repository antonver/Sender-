# Outreach drafts

Sends the outreach sheet's emails from your Zoho mailbox, or saves them as Zoho drafts.

```
python3 outreach.py 13 20 draft --dry-run   # preview, nothing happens
python3 outreach.py 13 20 draft             # save drafts, you send them from Zoho
python3 outreach.py 13 20 send              # send now, random 40-120 s pause between emails
```

Your name comes from `config.json`. At most 20 rows per run. Row numbers are the ones you see in Google Sheets. A row is emailed only if:
- your name is in **Sender** (take the company first),
- **Status** is not Email sent / Both sent / Replied / Not interested,
- **Generic email** has an address.

The report at the end lists what was sent, what failed, rows skipped with the reason (taken by someone else, already emailed...) and, last, the rows with no email, with website and phone, so you know what to do by hand: LinkedIn, website, phone. After a run, set Status in the sheet yourself: the script does not write to it. Ctrl+C stops a send run safely.

## One-time setup (10 minutes)

Needs Python 3.9 or newer. No packages to install. Our Zoho accounts are in the EU data center, so everything below uses `zoho.eu`.

1. Copy `config.example.json` to `config.json`. **Replace `YOUR_NAME` with your name**, exactly as you write it in the Sender column: `Anton`, `Bogdan`, `Miguel`, `Nguyen` or `Nikita`. Put the CSV link of the sheet that Anton gives you in `sheet_csv_url` (never commit it: anyone with the link can read the sheet). Keep `"zoho_domain": "zoho.eu"`.
2. Open https://api-console.zoho.eu, logged in with **your own** Swiftwater Zoho account: the mailbox you will send from.
3. On **Choose a Client Type**, click **CREATE NOW** under **Self Client**, then **OK**. If you already have clients there, click **Add Client** first.
4. Tab **Client Secret**: copy **Client ID** and **Client Secret** into `client_id` and `client_secret` in `config.json`.
5. Tab **Generate Code**:
   - Scope: `ZohoMail.messages.CREATE,ZohoMail.accounts.READ`
   - Time Duration: 10 minutes
   - Scope Description: anything, for example `outreach`
   - Click **CREATE** (if Zoho asks for an organization, choose Swiftwater) and copy the code.
6. Within those 10 minutes run: `python3 outreach.py auth <code>`. This is needed only once: the script saves a permanent refresh token in `config.json`.
7. Test on one of your rows: `python3 outreach.py <row> <row> draft`, then open Zoho Mail, folder **Drafts**. Use `send` once the draft looks right.

`config.json` holds your personal Zoho keys: keep it to yourself, never send it or commit it.

## Problems

- `CERTIFICATE_VERIFY_FAILED` on macOS: run `/Applications/Python 3.x/Install Certificates.command` once.
- `Put your name in config.json`: `name` is still `YOUR_NAME` (step 1).
- `Zoho refused the code`: the code expired, generate a new one (step 5).
- `HTTP 401` or `invalid_client`: Client ID or Secret is wrong in `config.json`, or you created the Self Client with another Zoho account.
- `KeyError: 'client_id'`: your `config.json` has the old format with `senders`. Copy `config.example.json` again and refill it (step 1).
- `The sheet has no column(s)`: someone renamed a column in the sheet. The script needs: Company, Sender, Status, Generic email, Email subject (FR), Email body (FR, ready to paste).
