#!/bin/zsh
cd "${0:A:h}"
export TMPDIR="${TMPDIR:-/tmp}"
count="${1:-30}"
log="$HOME/Library/Logs/swiftwater-outreach.log"
emails="$TMPDIR/outreach_next.txt"
{
  free="$(python3 outreach.py free)"
  if (( ${free:-$count} < count )); then
    echo "=== $(date '+%Y-%m-%d %H:%M') $free free rows"
    ./refill.sh
  fi
  echo "=== $(date '+%Y-%m-%d %H:%M') emails: next $count"
  caffeinate -i python3 -u outreach.py next "$count" send | tee "$emails"
  rows="$(sed -n 's/^Rows of this run: //p' "$emails")"
  if [[ -n "$rows" ]]; then
    echo "=== $(date '+%Y-%m-%d %H:%M') /outreach linkedin $rows"
    open -ga "Google Chrome"
    sleep 20
    caffeinate -i claude -p "/outreach linkedin $rows" --model claude-sonnet-5-5 --effort medium --chrome --permission-mode auto --permission-prompts none < /dev/null
  fi
  echo "=== $(date '+%Y-%m-%d %H:%M') report"
  python3 daily_report.py --emails "$emails"
  caffeinate -i claude -p "/report" --model claude-sonnet-5-5 --effort medium --permission-mode auto --permission-prompts none < /dev/null
  echo "=== $(date '+%Y-%m-%d %H:%M') done"
} >> "$log" 2>&1
