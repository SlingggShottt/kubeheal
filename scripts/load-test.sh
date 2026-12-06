#!/usr/bin/env bash
# Continuous requests to the app's Service, counting failures and which pod answered.
# Run it in its own terminal pane during the demo; Ctrl-C prints the summary.
#
#   ./scripts/load-test.sh                 # until Ctrl-C, ~20 req/s
#   ./scripts/load-test.sh -d 60           # 60 seconds
#   ./scripts/load-test.sh -q -o codes.txt # quiet, raw "<status> <pod>" lines (used by chaos-kill-pod.sh)
#
# A request "fails" if it is not HTTP 200 within 2 s (000 = connection refused/reset or timeout).
set -uo pipefail
cd "$(dirname "$0")" && . ./common.sh

DURATION=0 INTERVAL=0.05 OUT="" QUIET=0
while getopts "d:i:o:qh" opt; do
  case $opt in
    d) DURATION=$OPTARG ;;
    i) INTERVAL=$OPTARG ;;
    o) OUT=$OPTARG ;;
    q) QUIET=1 ;;
    *) sed -n '2,10p' "$0"; exit 0 ;;
  esac
done

LOG=${OUT:-$(mktemp)}
: >"$LOG"
STOP_FILE="$LOG.stop"
rm -f "$STOP_FILE"

summary() {
  local sent failed
  sent=$(wc -l <"$LOG")
  failed=$(awk '$1 != "200"' "$LOG" | wc -l)
  if [ "$QUIET" = 0 ]; then
    echo
    echo "${BOLD}Requests sent: $sent   failed: $failed${RESET}"
    echo "Answered by:"
    awk '$1 == "200" { n[$2]++ } END { for (p in n) printf "  %-32s %d\n", p, n[p] }' "$LOG" | sort
    awk '$1 != "200" { n[$1]++ } END { for (c in n) printf "  failed with HTTP %s: %d\n", c, n[c] }' "$LOG"
  fi
  [ -z "$OUT" ] && rm -f "$LOG"
  exit 0
}
trap summary INT TERM

start=$SECONDS
last_print=-1
while [ ! -f "$STOP_FILE" ]; do
  [ "$DURATION" -gt 0 ] && [ $((SECONDS - start)) -ge "$DURATION" ] && break
  resp=$(curl -s --max-time 2 -w '\n%{http_code}' "$APP_URL/" 2>/dev/null)
  code=${resp##*$'\n'}
  pod=$(sed -n 's/.*"pod":"\([^"]*\)".*/\1/p' <<<"${resp%$'\n'*}")
  echo "$code ${pod:--}" >>"$LOG"
  if [ "$QUIET" = 0 ] && [ $((SECONDS - start)) -ne $last_print ]; then
    last_print=$((SECONDS - start))
    sent=$(wc -l <"$LOG"); failed=$(awk '$1 != "200"' "$LOG" | wc -l)
    color=$GREEN; [ "$failed" -gt 0 ] && color=$RED
    printf '\r t=%4ss  sent=%-6s %sfailed=%-4s%s last=%s %-32s' \
      "$last_print" "$sent" "$color" "$failed" "$RESET" "$code" "${pod:--}"
  fi
  sleep "$INTERVAL"
done
summary
