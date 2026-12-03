#!/bin/zsh
cd "${0:A:h}"
export TMPDIR="${TMPDIR:-/tmp}"
target="${1:-1000}"
model="${LEADGEN_MODEL:-claude-opus-5-5}"
log="$HOME/Library/Logs/swiftwater-leadgen.log"

write_letters() {
  for batch in leadgen-data/letters/batch-<->.json(N); do
    [[ -f "${batch:r}.out.json" ]] && continue
    echo "=== $(date '+%Y-%m-%d %H:%M') /letters $batch"
    caffeinate -i claude -p "/letters $batch" --model "$model" --effort medium --permission-mode auto --permission-prompts none < /dev/null
  done
}

add_rows() {
  for rows in leadgen-data/rows/rows-<->.json(N); do
    python3 outreach.py add "$rows" && mv "$rows" "$rows.added"
  done
}

{
  echo "=== $(date '+%Y-%m-%d %H:%M') leadgen $target"
  caffeinate -i python3 -m leadgen companies --count $((target * 3))
  caffeinate -i python3 -m leadgen enrich --target "$target"
  caffeinate -i python3 -m leadgen verify
  python3 -m leadgen batches --size 20
  write_letters
  python3 -m leadgen rows
  write_letters
  python3 -m leadgen rows
  add_rows
  python3 -m leadgen status
  echo "=== $(date '+%Y-%m-%d %H:%M') leadgen done"
} >> "$log" 2>&1
