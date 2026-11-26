# Outreach sender

Sends the outreach sheet's emails from your Zoho mailbox, or saves them as Zoho drafts. Needs Python 3.9 or newer, nothing to install.

## Setup (once, 10 minutes)

1. `git clone https://github.com/antonver/Sender-.git` and open the `Sender-` folder.
2. Put the `config.json` that Anton sent you in this folder.
3. In `config.json`, change these fields and nothing else:
   - `name`: your name, exactly as in the Sender dropdown of the sheet: `Anton`, `Bogdan`, `Miguel`, `Nguyen` or `Nikita`.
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
