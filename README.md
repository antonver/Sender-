# Outreach drafts

Sends the outreach sheet's emails from your Zoho mailbox, or saves them as Zoho drafts, and keeps Sender and Status in the sheet up to date.

```
python3 outreach.py 13 20 draft --dry-run   # preview, nothing happens
python3 outreach.py 13 20 draft             # save drafts, you send them from Zoho
python3 outreach.py 13 20 send              # send now, random 40-120 s pause between emails
```

Your name comes from `config.json`. At most 20 rows per run. Row numbers are the ones you see in Google Sheets.

For every row in the range:
- **Sender empty**: the script writes your name there (the company is yours now), then emails it.
- **Sender is you** (any case: `anton` = `Anton`): emailed.
- **Sender is someone else**: skipped, only they contact this company. If you agreed to swap, change Sender in the sheet first.
- **Status** already Email sent / Both sent / Replied / Not interested: skipped.
- **No email** in Generic email: Sender is set to you and the row is listed at the end with website and phone, so you find the contact yourself (LinkedIn, website, phone).

After an email is **sent**, Status becomes `Email sent` (or `Both sent` if it was `LinkedIn sent`). Drafts do not change Status: set it yourself once you send them from Zoho. `--dry-run` changes nothing. Ctrl+C stops a send run safely.

## One-time setup (10 minutes)

Needs Python 3.9 or newer. No packages to install. Our Zoho accounts are in the EU data center, so everything below uses `zoho.eu`.

1. Copy `config.example.json` to `config.json`. **Replace `YOUR_NAME` with your name**, exactly as in the Sender dropdown: `Anton`, `Bogdan`, `Miguel`, `Nguyen` or `Nikita`. Ask Anton for `sheet_csv_url`, `sheet_script_url` and `sheet_secret` and put them in. Never commit them: they give read and write access to the sheet. Keep `"zoho_domain": "zoho.eu"`.
2. Open https://api-console.zoho.eu, logged in with **your own** Swiftwater Zoho account: the mailbox you will send from.
3. On **Choose a Client Type**, click **CREATE NOW** under **Self Client**, then **OK**. If you already have clients there, click **Add Client** first.
4. Tab **Client Secret**: copy **Client ID** and **Client Secret** into `client_id` and `client_secret` in `config.json`.
5. Tab **Generate Code**:
   - Scope: `ZohoMail.messages.CREATE,ZohoMail.accounts.READ`
   - Time Duration: 10 minutes
   - Scope Description: anything, for example `outreach`
   - Click **CREATE** (if Zoho asks for an organization, choose Swiftwater) and copy the code.
6. Within those 10 minutes run: `python3 outreach.py auth <code>`. This is needed only once: the script saves a permanent refresh token in `config.json`.
7. Test on one free row: `python3 outreach.py <row> <row> draft`. Your name appears in Sender, the draft appears in Zoho Mail, folder **Drafts**. Use `send` once the draft looks right.

`config.json` holds your personal Zoho keys and the sheet secret: keep it to yourself, never send it or commit it.

## Sheet script (Anton, once)

The script writes Sender and Status through a small Apps Script inside the Google Sheet (`sheet_webapp.gs`).

0. The file must be a real Google Sheet, not an uploaded `.xlsx` (an `XLSX` badge next to the title means it is not, and there is no Extensions menu). Convert it: **File**, **Save as Google Sheets**. Work only in the new copy from now on: share it with the team, set link sharing to **Anyone with the link: Viewer**, and build the new `sheet_csv_url` from its address: `https://docs.google.com/spreadsheets/d/<id>/export?format=csv&gid=<gid>` (`<id>` is between `/d/` and `/edit`, `<gid>` is after `gid=` when the outreach tab is open). The tab must be named `Outreach`.
1. Make a secret: `python3 -c "import secrets; print(secrets.token_urlsafe(24))"`
2. In the Google Sheet: **Extensions**, **Apps Script**. Delete the sample code, paste `sheet_webapp.gs`, replace `PUT_A_LONG_RANDOM_SECRET_HERE` with the secret, save.
3. **Deploy**, **New deployment**, gear icon, **Web app**. Execute as: **Me**. Who has access: **Anyone**. **Deploy**, then allow access with your Google account.
4. Copy the **Web app URL**. Send the URL and the secret privately to the team for `sheet_script_url` and `sheet_secret`.
5. After changing the code later: **Deploy**, **Manage deployments**, pencil, Version: **New version**, **Deploy**. The URL stays the same.

The sheet script finds the tab by its name, `Outreach`. If you rename the tab, update `SHEET_NAME` in the script and redeploy (step 5).

## Problems

- `CERTIFICATE_VERIFY_FAILED` on macOS: run `/Applications/Python 3.x/Install Certificates.command` once.
- `Put your name in config.json`: `name` is still `YOUR_NAME` (step 1).
- `... is not in the Sender dropdown`: `name` in `config.json` is not one of the dropdown names (step 1).
- `Fill sheet_script_url and sheet_secret`: ask Anton for them (step 1).
- `wrong sheet_secret`: the secret changed, ask Anton for the current one.
- `rows moved, run the script again`: someone inserted or deleted rows while the script ran. Run it again.
- `Unexpected answer from https://script.google.com/...`: the sheet script is not deployed for **Anyone**, or the URL is old. Anton redeploys it.
- `Zoho refused the code`: the code expired, generate a new one (step 5).
- `HTTP 401` or `invalid_client`: Client ID or Secret is wrong in `config.json`, or you created the Self Client with another Zoho account.
- `Status NOT updated ..., set it by hand`: the email went out, only the sheet update failed. Set Status yourself.
- `The sheet has no column(s)`: someone renamed a column in the sheet. The script needs: Company, Sender, Status, Generic email, Email subject (FR), Email body (FR, ready to paste).
