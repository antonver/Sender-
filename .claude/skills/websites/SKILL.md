---
name: websites
description: Looks up with WebSearch the websites that `python3 -m leadgen enrich` could not guess and writes them to leadgen-data/websites.json. Runs only when the user or refill.sh types /websites.
disable-model-invocation: true
---

# Websites leadgen could not find

Work in the repository folder. Never ask anything: nobody can answer.

1. `python3 -m leadgen missing-websites` prints the companies without a website as JSON: SIREN, registry name, brands, address, directors. If it prints `[]`, say so and stop.
2. For each company:
   - Search with WebSearch: the name or a brand plus the city, a director plus the city, the SIREN.
   - Accept a site only if it names the SIREN (legal notice page) or the same name and address. Open it with WebFetch when unsure.
   - Directories and aggregators (societe.com, pappers, verif.com, pagesjaunes, kompass, LinkedIn, Facebook…), marketplaces, and a parent group's site that does not name this company do not count. For notaries an office site on `*.notaires.fr` counts.
   - Never fetch a search engine's result pages yourself.
3. Add what you found to `leadgen-data/websites.json`, a JSON object `{"<siren>": "<homepage URL>"}`. Keep the entries already there; create the file if it does not exist.
4. Report one line: found N of M.
