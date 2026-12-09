#!/bin/zsh
cd "${0:A:h}"
setopt null_glob
count="${1:-80}"
model="${REFILL_MODEL:-claude-opus-5-5}"

ask_claude() {
  caffeinate -i claude -p "$1" --model "$model" --effort medium --permission-mode auto --permission-prompts none < /dev/null
}

write_letters() {
  for batch in leadgen-data/letters/batch-[0-9][0-9][0-9].json; do
    [[ -f "${batch:r}.out.json" ]] || ask_claude "/letters $batch"
  done
}

echo "=== $(date '+%Y-%m-%d %H:%M') refill $count"
caffeinate -i python3 -m leadgen companies --from-sheet --count "$count"
caffeinate -i python3 -m leadgen enrich
ask_claude "/websites"
caffeinate -i python3 -m leadgen enrich
caffeinate -i python3 -m leadgen verify
python3 -m leadgen batches
write_letters
python3 -m leadgen rows
write_letters
python3 -m leadgen rows
for rows in leadgen-data/rows/rows-[0-9][0-9][0-9].json; do
  python3 outreach.py add "$rows" && mv "$rows" "$rows.added"
done
python3 -m leadgen status
echo "=== $(date '+%Y-%m-%d %H:%M') refill done"
