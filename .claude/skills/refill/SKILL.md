---
name: refill
description: Adds new companies to the Outreach tab. Takes the next companies of the Clients and Lawyers tabs, runs leadgen to find their website, director email and phones, looks up the websites the script could not find, writes the letters and appends the rows. Runs only when the user or daily.sh types /refill, optionally with the number of companies to take.
argument-hint: "[companies]"
arguments: [count]
disable-model-invocation: true
---

# Refill the Outreach tab

Work in the repository folder, where `outreach.py` and `config.json` are. Never ask anything: nobody can answer. Take `$count` companies, or 80 if it is empty: about a third of them become rows.

The `python3 -m leadgen` commands reach the company registry, DNS over HTTPS, every company website and mail servers on port 25: run them outside the sandbox. `enrich` takes several minutes: run it in the background and wait until it exits.

1. `python3 -m leadgen companies --from-sheet --count <count>`: the next companies of the Clients and Lawyers tabs, Priority 3, then 2, then 1, never 0, skipping those already in Outreach. If it takes 0 companies, report "Clients and Lawyers have no company left with Priority 1 to 3" and stop.
2. `python3 -m leadgen enrich`.
3. Websites the script did not find: `python3 -m leadgen missing-websites` prints them. For each one:
   - Search with WebSearch: the name or a brand plus the city, a director plus the city, the SIREN.
   - Accept a site only if it names the SIREN (legal notice page) or the same name and address. Open it with WebFetch when unsure.
   - Directories and aggregators (societe.com, pappers, verif.com, pagesjaunes, kompass, LinkedIn, Facebook…), marketplaces, and a parent group's site that does not name this company do not count. For notaries an office site on `*.notaires.fr` counts.
   - Never fetch a search engine's result pages yourself.

   Add what you found to `leadgen-data/websites.json`, a JSON object `{"<siren>": "<homepage URL>"}`; keep the entries already there. Then run `python3 -m leadgen enrich` again: it redoes exactly those companies.
4. `python3 -m leadgen verify`. It only prints a line when port 25 is closed.
5. `python3 -m leadgen batches`. For each `leadgen-data/letters/batch-NNN.json` that has no `batch-NNN.out.json`, write the letters as `.claude/skills/letters/SKILL.md` says, with that file as `$batch`.
6. `python3 -m leadgen rows`. If it prints a new batch of letters to rewrite, do step 5 for that batch and run `rows` once more.
7. For each `leadgen-data/rows/rows-NNN.json`: run `python3 outreach.py add <file>`, then rename the file to `rows-NNN.json.added`, so it is never added twice.

## Report

A few lines: companies taken, websites found by the script and by you, usable companies, rows added with their sheet row numbers, companies the letter writer skipped and why, rows not added, and the output of `python3 -m leadgen status`.
