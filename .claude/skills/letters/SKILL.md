---
name: letters
description: Writes the outreach texts (LinkedIn note, email subject, email paragraphs, WhatsApp message) for one batch file made by `python3 -m leadgen batches`. Runs only when the user types /letters with the path of a batch file, or when /refill follows it for a batch.
argument-hint: "leadgen-data/letters/batch-NNN.json"
arguments: [batch]
disable-model-invocation: true
---

# Letters for $batch

Work in the repository folder. Read `$batch`: a JSON list, one item per company, with the facts collected from the public registry and from the company's own website. Write the texts for every item into `$batch` with `.json` replaced by `.out.json`. Never ask anything: nobody can answer.

## Output

A JSON list, one object per input item, in the same order, with exactly these keys:

- `siren`: copied from the input.
- `linkedin_note`: at most 280 characters, first person plural: we are recent graduates building an AI company for small businesses, we looked at the company, we would like to send a short proposal. At most one question mark.
- `email_subject`: the company name as written on its website, without the legal form, then ` : ` and 2 to 4 words about its own work (products, process, region), such as `Inter-Inox : vos catalogues PDF`. No "IA", no digit, no question mark, at most 45 characters.
- `email_paragraphs`: a list of 3 or 4 paragraphs, 110 to 175 words in total. Do not write "Bonjour," or the signature: the code adds them. Content, in this order:
  1. We are recent graduates building an AI company for small and medium businesses, we look for our first clients and do useful projects only.
  2. One or two concrete facts about the company taken from its pages (products, customers, region, history), then one or two probable problems written as assumptions ("nous supposons…"), such as client data pasted into free AI tools, repetitive office work, information spread across mail and files, plus the segment hints below.
  3. Our company is not registered yet, so our prices are very low. We sign any document drafted by their lawyers and will register the company if the project motivates them.
  4. One soft question for a 15-minute call.
- `whatsapp`: only when `needs_whatsapp` is true, otherwise an empty string. 60 to 350 characters, vouvoiement: who we are in one sentence, the fact about the company, one soft question. No link, no signature: the code adds where the number comes from and how to say STOP.
- `hook`: the fact you used, one short sentence in French, for the sheet.
- `skip`: an empty string, or the reason to drop the company: the pages describe another company, a big national group, an activity that has nothing to do with the segment, or a site with no real content. A skipped item still needs `siren` and `skip`; leave the other keys empty.

## Rules

- French, vouvoiement. Only facts present in the input. No invented numbers, no references or past clients, no promises of results.
- No dash characters (— or –, or a hyphen between spaces), no bold, no lists inside the texts.
- Use the name people use for the company (brand or site name), not the registry name in capitals.
- Segment hints, always as assumptions:
  - Law firms (avocats, notaires, huissiers): the offer is for the firm itself, stress professional secrecy, offer no legal service.
  - Insurance brokers: client files and contracts spread across tools, quotes from several insurers, renewals.
  - Wholesale (food and drinks, building, plumbing, electrical, industrial supplies): orders and price requests by mail or phone, technical questions about references, product sheets, catalogues.
  - Transport and freight: transport orders and quote requests by mail or phone, customers asking where their goods are, delivery documents (CMR, delivery notes) to file and send.
  - Perfumery and cosmetics: product sheets and regulatory files (ingredient lists, safety documents), answers to retailers and distributors.
  - Chemicals: safety data sheets (FDS), labels and regulatory answers, technical questions from customers.
- If an item has `problems` and `previous_letter`, rewrite that letter so every listed problem is gone and keep what was fine.

## Check before finishing

Run `python3 -m leadgen check "<output file>"`. It prints the problems of each letter. Fix them in the output file and run it again until it prints `no problems`.
