#!/bin/zsh
cd "${0:A:h}"
export TMPDIR="${TMPDIR:-/tmp}"
count="${1:-10}"
log="$HOME/Library/Logs/swiftwater-outreach.log"
{
  echo "=== $(date '+%Y-%m-%d %H:%M') /outreach next $count"
  open -ga "Google Chrome"
  sleep 20
  caffeinate -i claude -p "/outreach next $count" --chrome --permission-mode auto --permission-prompts none
  echo "=== $(date '+%Y-%m-%d %H:%M') exit $?"
} >> "$log" 2>&1
