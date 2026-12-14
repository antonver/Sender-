# leadgen: French companies, their director's email and phone

`leadgen` picks small French companies from the public company registry. For each one it finds the website, reads it, guesses the director's email address and checks it with the recipient's mail server, without sending anything. It also collects the phone numbers shown on the site.

Python 3.9 or newer, standard library only, nothing to install. Run every command from the repository root (the folder with `outreach.py`). Everything is written to `leadgen-data/`, which git ignores.

## Quick start

```
git clone https://github.com/antonver/Sender-.git
cd Sender-
python3 -m leadgen companies --count 60      # 60 companies from the registry
python3 -m leadgen enrich                    # website, director email, phones
python3 -m leadgen status                    # counts
```

The result is `leadgen-data/enriched.jsonl`, one JSON object per company:

| Field | Content |
| --- | --- |
| `company` | registry data: `siren`, `name`, `full_name`, `brands`, `segment`, `naf`, `headcount`, `address`, `city`, `people` (directors with role), `finances` |
| `website` | `url`, `evidence` (why we think the site is theirs), `how` (`domain guess` or `websites.json`) |
| `email` | the email result, see [Emails](#emails) |
| `phone` | first landline found on the site, national format `0XXXXXXXXX` |
| `mobile` | first mobile number (06 or 07) found on the site |
| `usable` | `true` when the site has text and there is an email address or a mobile number |
| `reason` | why it is not usable: `no website`, `no facts on the website`, `no email and no mobile` |

## 1. Companies

`python3 -m leadgen companies --count N` asks `recherche-entreprises.api.gouv.fr` (free, no key) for active companies of 3 to 49 employees and splits N evenly across the segments of `SEGMENTS` in `leadgen/registry.py`. Each segment is a list of NAF codes: edit that dictionary to target other activities. Holding companies listed as directors are followed one level to reach the real person. Running it again adds companies and skips those already collected.

If a `config.json` of the outreach sheet is present, companies already in the sheet are skipped. Without it nothing is skipped.

## 2. Websites

`enrich` first guesses the domain from the company name (`name.fr`, `name.com`, without legal forms) and keeps a site only if it shows the SIREN, or the company name and its postal code. It does not query search engines. Expect a website for roughly a quarter of the companies.

For the others:

1. `python3 -m leadgen missing-websites` prints them as JSON (SIREN, name, brands, address, directors).
2. Look each one up. Claude Code with WebSearch does this well. Accept a site only if it names the SIREN (legal notice page) or the same name and address. Directories (societe.com, pappers, pagesjaunes, LinkedIn…) do not count.
3. Write what you found to `leadgen-data/websites.json`: `{"<siren>": "https://www.example.fr/", ...}`.
4. Run `python3 -m leadgen enrich` again: it redoes exactly those companies.

## 3. Emails

For each company, at most two directors are tried, the most senior first. The `email` field always has `domain`, `generic` (the best contact address found on the site, like `contact@`) and `people`. `how` says what happened:

| `how` | Meaning | Address to use |
| --- | --- | --- |
| `found on site` | an address matching the director's name is on the site | `email` |
| `bar directory` | law firm: found in the Lille bar directory | `email` |
| `verified by smtp` | the mail server accepted the guessed address and rejects random ones | `email` |
| `catch-all guess` | the server accepts every address, so no check is possible; first guess | `email`, may bounce |
| `all candidates rejected` | the server rejected every guess | `generic` |
| `unverified (port 25 closed)` | not checked, see [Port 25](#port-25) | `generic`; the unchecked guess is in `guess` |
| `unverified (blocked)` / `unverified (unreachable)` | the server refused to talk to us or did not answer | `generic`; guess in `guess` |
| `no mail server` | the domain has no MX record | none |
| `no director` | the registry lists no person | `generic` |

Guesses follow the patterns French companies use most: `prenom@` first for companies under 50 people, `p.nom@` and `prenom.nom@` for law firms, `pnom@` for larger ones. A pattern seen on the site goes first. Each person gets 8 candidates.

Never send to an address from `guess`: it was not checked and may bounce, which hurts your domain.

## Port 25

### Why it matters

The check talks to the recipient's mail server the way another mail server would: connect to its MX host on TCP port 25, `EHLO`, `MAIL FROM:<>`, `RCPT TO:<candidate>`, then `QUIT`. Reply 250 means the mailbox exists, 550 means it does not. `DATA` is never sent, so no email is delivered. Before the candidates, the script tries a random address (if it is accepted, the domain is catch-all and nothing can be checked) and an address already known from the site (if that one is refused, the server is blocking us).

So the machine running `enrich` or `verify` needs **outbound TCP port 25**. Check it:

```
nc -vz -w 5 aspmx.l.google.com 25
python3 -c "from leadgen.mail import port_25_open; print(port_25_open())"
```

### Where it is open

| Network | Port 25 out | Source |
| --- | --- | --- |
| Office fiber line (Orange) | open | tested |
| Home box (SFR) | closed | tested |
| Mobile hotspot | closed | tested |
| Heroku | closed | Heroku docs |
| AWS, Google Cloud, Azure, DigitalOcean | closed by default | provider docs |
| OVH or Contabo VPS, about 5 € a month | open | provider docs |

Most home and mobile internet providers block it to stop spam from infected computers.

### Ports 587, 465 and 2525 do not replace it

Those ports are for sending your own mail through your own provider, after logging in. A recipient's server receives mail from other servers on port 25 only. Tested: Google and Microsoft mail servers do not answer on 587, 465 or 2525, and OVH answers on 587 but drops a session that does not log in. A relay such as SendGrid, Mailgun or Zoho SMTP delivers real emails and does not say whether a mailbox exists at the moment you give it the address, so it cannot be used for checking.

### An open port is not always enough

Home internet addresses are listed in the Spamhaus PBL. Some mail servers (OVH, Altospam) refuse to talk to such addresses, and the result is `unverified (blocked)`. Google and Microsoft still answer. A VPS address works best.

### When port 25 is closed

`enrich` still runs: it notices that port 25 is closed once and stops trying, so guesses are stored as `unverified (port 25 closed)`. Later, on a network where port 25 is open, run `python3 -m leadgen verify`: it rechecks only those companies.

### Be polite

At most 2 SMTP sessions run at once, with 4 seconds between connections to the same server, and one session per company. The script introduces itself with `EHLO swiftwaterai.tech` (`SENDER_HOST` in `leadgen/mail.py`): if you run it for yourself, put your own domain there.

## 4. Phones

Phone numbers come from the company's own pages only. `phone` is a landline (good for a call), `mobile` an 06 or 07 number. Mobile numbers are rare: a few companies out of a hundred.

## For Claude Code

- `companies`, `enrich` and `verify` make many network requests and run for minutes. Start them in the background and follow `leadgen-data/enriched.jsonl` as it grows.
- They reach `recherche-entreprises.api.gouv.fr`, `dns.google`, `cloudflare-dns.com`, every company website, and mail servers on port 25. A sandbox with a network allowlist blocks most of that, and port 25 does not go through an HTTP proxy at all, so run these three commands outside the sandbox.
- The website lookup of step 2 is the part where Claude helps most: run `missing-websites`, search each company with WebSearch, check the legal notice page, write `websites.json`, run `enrich` again.

## Swiftwater only: the outreach sheet

These steps need the outreach sheet's `config.json` and are not needed to find emails:

- `python3 -m leadgen companies --from-sheet --count N` takes the companies from the sheet's Clients and Lawyers tabs instead of the registry: Priority 3, then 2, then 1, never 0, skipping those already in the Outreach tab.
- `python3 -m leadgen companies --sirens list.txt --segment "Würth group" --pitch "<what the letters must say>"` takes the SIRENs of a file for a campaign: `/letters` writes their texts from the pitch instead of the usual offer.
- `python3 -m leadgen batches` writes `leadgen-data/letters/batch-NNN.json` for usable companies.
- `/letters <batch file>` (Claude Code skill in `.claude/skills/letters`) writes the LinkedIn note, the email and the WhatsApp text.
- `python3 -m leadgen rows` checks the letters and writes `leadgen-data/rows/rows-NNN.json`; `python3 outreach.py add <rows file>` appends them to the sheet.
- `./refill.sh [companies]` runs the whole chain, with Claude for the website lookup of step 2 (`/websites`) and for the letters. `daily.sh` runs it when fewer than 30 rows of the Outreach tab are free.

## Personal data

Directors' names and work addresses are personal data under the GDPR. In France, B2B emails about the person's job are allowed without prior consent as long as each message says where the address comes from and offers an easy way to opt out.
