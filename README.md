# Outreach drafts

Sends the outreach sheet's emails from your Zoho mailbox, or saves them as Zoho drafts.

```
python3 outreach.py 13 20 Miguel draft --dry-run   # preview, nothing happens
python3 outreach.py 13 20 Miguel draft             # save drafts, you send them from Zoho
python3 outreach.py 13 20 Miguel send              # send now, random 40-120 s pause between emails
```

At most 20 rows per run. Row numbers are the ones you see in Google Sheets. A row is emailed only if:
- your name is in **Sender** (take the company first),
- **Status** is not Email sent / Both sent / Replied / Not interested,
- **Generic email** has an address.

The report at the end lists what was sent, what failed, rows skipped with the reason (taken by someone else, already emailed...) and, last, the rows with no email, with website and phone, so you know what to do by hand: LinkedIn, website, phone. After a run, set Status in the sheet yourself: the script does not write to it. Ctrl+C stops a send run safely.

## One-time setup (10 minutes)

Needs Python 3.9 or newer. No packages to install.

1. Copy `config.example.json` to `config.json`. Replace `Miguel` with your name exactly as you write it in the Sender column. Put the CSV link of the sheet that Anton gives you in `sheet_csv_url` (never commit it: anyone with the link can read the sheet).
2. Check your Zoho region: if your mailbox opens on `mail.zoho.eu`, keep `"zoho_domain": "zoho.eu"`; on `mail.zoho.com`, write `zoho.com`.
3. Open https://api-console.zoho.eu (or `.com`), **Add Client**, **Self Client**, **Create**. Copy Client ID and Client Secret into `config.json`.
4. In the same Self Client, tab **Generate Code**:
   - Scope: `ZohoMail.messages.CREATE,ZohoMail.accounts.READ`
   - Time duration: 10 minutes, any description, **Create**, copy the code.
5. Within those 10 minutes run: `python3 outreach.py auth Miguel <code>`
6. Try `python3 outreach.py <row> <row> Miguel draft` on one of your rows and look in Zoho Mail, folder Drafts. Use `send` once the draft looks right.

`config.json` holds your personal Zoho keys: keep it to yourself, never send it or commit it.

## Problems

- `CERTIFICATE_VERIFY_FAILED` on macOS: run `/Applications/Python 3.x/Install Certificates.command` once.
- `Zoho refused the code`: the code expired, generate a new one (step 4).
- `The sheet has no column(s)`: someone renamed a column in the sheet. The script needs: Company, Sender, Status, Generic email, Email subject (FR), Email body (FR, ready to paste).
