---
name: letters
description: Writes the outreach texts (LinkedIn note, email subject, email paragraphs, WhatsApp message) for one batch file made by `python3 -m leadgen batches`. Runs only when the user types /letters with the path of a batch file, or when refill.sh types it.
argument-hint: "leadgen-data/letters/batch-NNN.json"
arguments: [batch]
disable-model-invocation: true
---

# Letters for $batch

Work in the repository folder. Read `$batch`: a JSON list, one item per company, with the facts collected from the public registry and from the company's own website. Write the texts for every item into `$batch` with `.json` replaced by `.out.json`. Never ask anything: nobody can answer.

## Output

A JSON list, one object per input item, in the same order, with exactly these keys:

- `siren`: copied from the input.
Every text carries one **idea**: one agent that does one concrete task for one role in their company, told as what goes in and what comes out, such as "un agent qui lit chaque demande de prix reçue par mail, retrouve les références dans votre catalogue et prépare le devis que votre commercial n'a plus qu'à valider". Choose the task from their pages and the trade hints below, so it fits this company. Never retell what the company does, sells, where it works or when it was founded: the reader knows it.

- `linkedin_note`: at most 280 characters, first person plural: we are recent graduates building AI agents, the idea, we would like to send a short proposal. At most one question mark.
- `email_subject`: the company name as written on its website, without the legal form, then ` : ` and 2 to 4 words naming the idea, such as `Equilabo : vos devis préparés`. No "IA", no digit, no question mark, at most 45 characters.
- `email_paragraphs`: a list of exactly 3 short paragraphs, 50 to 100 words in total. Do not write "Bonjour," or the signature: the code adds them. Content, in this order:
  1. One sentence: we are recent graduates building AI agents for small and medium businesses and look for our first clients.
  2. The idea, in two or three sentences, and the time or the errors it saves, as an assumption.
  3. Our company is not registered yet, so our prices are very low and we sign any document drafted by their lawyers; then one soft question for a 15-minute call.
- `whatsapp`: only when `needs_whatsapp` is true, otherwise an empty string. 60 to 350 characters, vouvoiement: who we are in a few words, the idea, one soft question. No link, no signature: the code adds where the number comes from and how to say STOP.
- `hook`: the idea, one short sentence in French, for the sheet.
- `skip`: an empty string, or the reason to drop the company: the pages describe another company, a big national group, an activity that has nothing to do with the segment, or a site with no real content. A skipped item still needs `siren` and `skip`; leave the other keys empty.

An item with a non-empty `pitch` is part of a campaign the user chose. The pitch is the idea: paragraphs 2 and 3, the note, the subject and the WhatsApp message say what the pitch says, in French and in your own words, its numbers, aims and offer included; paragraph 1 stays as above. Never skip such an item for belonging to a group.

## Rules

- French, vouvoiement. Only facts present in the input. No invented numbers, no references or past clients, no promises of results.
- No dash characters (— or –, or a hyphen between spaces), no bold, no lists inside the texts.
- Use the name people use for the company (brand or site name), not the registry name in capitals.
- Trade hints, tasks to pick the idea from:
  - Law firms (avocats, notaires, huissiers): agents for the lawyers, notaries or bailiffs that prepare files and answer routine requests, for the firm itself, with professional secrecy; offer no legal service.
  - Insurance brokers: agents for the brokers that gather client files and contracts, compare quotes from several insurers and prepare renewals.
  - Wholesale (food and drinks, building, plumbing, electrical, industrial supplies): agents for the sales team that answer technical questions about references, turn orders and price requests received by mail or phone into quotes, and find product sheets.
  - Transport and freight: agents for the operations team that take transport orders and quote requests, tell customers where their goods are, and file delivery documents (CMR, delivery notes).
  - Perfumery and cosmetics: agents for the chemists and formulators that prepare ingredient lists, safety documents and regulatory files, and answer retailers and distributors.
  - Chemicals: agents for the chemists that prepare safety data sheets (FDS), labels and regulatory answers, and answer customers' technical questions.
- If an item has `problems` and `previous_letter`, rewrite that letter so every listed problem is gone and keep what was fine.

## Check before finishing

Run `python3 -m leadgen check "<output file>"`. It prints the problems of each letter. Fix them in the output file and run it again until it prints `no problems`.
