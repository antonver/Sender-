#!/bin/zsh
cd "${0:A:h}"
export TMPDIR="${TMPDIR:-/tmp}"
count="${1:-30}"
log="$HOME/Library/Logs/swiftwater-outreach.log"
{
  free="$(python3 outreach.py free)"
  if (( ${free:-$count} < count )); then
    echo "=== $(date '+%Y-%m-%d %H:%M') /refill, $free free rows"
    caffeinate -i claude -p "/refill" --model claude-opus-5-5 --effort medium --permission-mode auto --permission-prompts none < /dev/null
  fi
  echo "=== $(date '+%Y-%m-%d %H:%M') /outreach next $count"
  open -ga "Google Chrome"
  sleep 20
  caffeinate -i claude -p "/outreach next $count" --model claude-sonnet-5-5 --effort medium --chrome --permission-mode auto --permission-prompts none
  echo "=== $(date '+%Y-%m-%d %H:%M') exit $?"
} >> "$log" 2>&1
