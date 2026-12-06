#!/usr/bin/env bash
# Inject one failure, measure how long Kubernetes takes to heal it, and count failed user requests
# from a background load test (scripts/load-test.sh) running the whole time.
#
#   ./scripts/chaos-kill-pod.sh [scenario] [--csv FILE] [--no-load]
#
#   pod        D1  delete a random pod          -> ReplicaSet creates a replacement     (default)
#   crash      D2  POST /chaos/crash            -> kubelet restarts the container (RESTARTS +1)
#   unhealthy  D3  POST /chaos/unhealthy        -> liveness fails 3x, kubelet restarts the container
#   not-ready  D4  POST /chaos/not-ready        -> pod leaves the Service, no restart; recover after 10 s
#   all        D5  delete every app pod         -> back to 3/3
#
# Recovery = from the moment the failure is injected until the app is back at full strength
# (D4: until the pod is back in the Service after /chaos/recover).
# --csv appends "date,scenario,recovery_s,detail,sent,failed" for docs/RESULTS.md.
set -uo pipefail
cd "$(dirname "$0")" && . ./common.sh

SCENARIO=pod CSV="" LOAD=1 REPLICAS=${REPLICAS:-3} TIMEOUT=${TIMEOUT:-90}
while [ $# -gt 0 ]; do
  case $1 in
    pod|crash|unhealthy|not-ready|all) SCENARIO=$1 ;;
    --csv) CSV=$2; shift ;;
    --no-load) LOAD=0 ;;
    *) sed -n '2,16p' "$0"; exit 2 ;;
  esac
  shift
done

say()  { echo "${CYAN}[$(date +%T)]${RESET} $*"; }
fail() { echo "${RED}$*${RESET}" >&2; stop_load; exit 1; }

# Wait until "$@" succeeds; print elapsed seconds since $T0.
wait_for() {
  local what=$1; shift
  local deadline=$((SECONDS + TIMEOUT))
  until "$@"; do
    [ $SECONDS -ge $deadline ] && fail "Timed out after ${TIMEOUT}s waiting for: $what"
    sleep 0.3
  done
  local t; t=$(elapsed "$T0")
  say "$what ${BOLD}(+${t} s)${RESET}"
  LAST=$t
}

LOAD_LOG=$(mktemp)
start_load() {
  [ "$LOAD" = 1 ] || return 0
  ./load-test.sh -q -o "$LOAD_LOG" & LOAD_PID=$!
  sleep 2   # some baseline traffic before the failure
}
stop_load() {
  [ "$LOAD" = 1 ] && [ -n "${LOAD_PID:-}" ] || return 0
  sleep 2   # and some after
  touch "$LOAD_LOG.stop"; wait "$LOAD_PID" 2>/dev/null
  SENT=$(wc -l <"$LOAD_LOG"); FAILED=$(awk '$1 != "200"' "$LOAD_LOG" | wc -l)
  rm -f "$LOAD_LOG" "$LOAD_LOG.stop"
}

# --- preconditions -----------------------------------------------------------------------
[ "$(ready_count)" -eq "$REPLICAS" ] || fail "Expected $REPLICAS Ready pods, found $(ready_count). Wait and retry."
VICTIM=$(pod_table | awk '{print $1}' | shuf -n1)
BEFORE=$(pod_table | awk '{print $1}' | sort)
RESTARTS0=$(pod_restarts "$VICTIM")

all_new_pods_ready() {   # $REPLICAS Ready pods, and $1 of them are not in $BEFORE
  local now_pods; now_pods=$(pod_table | awk '$2 == "true" {print $1}' | sort)
  [ "$(wc -l <<<"$now_pods")" -eq "$REPLICAS" ] && [ -n "$now_pods" ] &&
    [ "$(comm -13 <(echo "$BEFORE") <(echo "$now_pods") | wc -l)" -ge "$1" ]
}
replacement_created() { [ "$(comm -13 <(echo "$BEFORE") <(kc get pods -l "$SELECTOR" -o name | sed 's|pod/||' | sort) | wc -l)" -ge "$1" ]; }
restarted()     { [ "$(pod_restarts "$VICTIM")" -gt "$RESTARTS0" ]; }
victim_ready()  { [ "$(pod_ready "$VICTIM")" = "true" ]; }
victim_unready(){ [ "$(pod_ready "$VICTIM")" != "true" ]; }
out_of_service(){ ! pod_in_endpoints "$VICTIM"; }
in_service()    { pod_in_endpoints "$VICTIM"; }

TARGET="victim: $VICTIM"; [ "$SCENARIO" = all ] && TARGET="victims: all $REPLICAS pods"
echo "${BOLD}Scenario: $SCENARIO${RESET}   app: $APP_URL   $TARGET"
start_load
DETAIL=""

case $SCENARIO in
  pod)
    T0=$(now); say "kubectl delete pod $VICTIM"
    kc delete pod "$VICTIM" --wait=false >/dev/null
    wait_for "ReplicaSet created a replacement pod" replacement_created 1
    wait_for "replacement Ready, $REPLICAS/$REPLICAS again" all_new_pods_ready 1
    RECOVERY=$LAST ;;
  all)
    T0=$(now); say "kubectl delete pods -l $SELECTOR (all $REPLICAS)"
    kc delete pods -l "$SELECTOR" --wait=false >/dev/null
    wait_for "ReplicaSet created $REPLICAS replacements" replacement_created "$REPLICAS"
    wait_for "all $REPLICAS replacements Ready" all_new_pods_ready "$REPLICAS"
    RECOVERY=$LAST ;;
  crash|unhealthy)
    say "POST /chaos/$SCENARIO to $VICTIM"
    T0=$(now); chaos_post "$VICTIM" "$SCENARIO"
    [ "$SCENARIO" = unhealthy ] && wait_for "readiness failed, pod drained from the Service" out_of_service
    wait_for "kubelet restarted the container (RESTARTS $RESTARTS0 -> $(( RESTARTS0 + 1 )))" restarted
    DETAIL="restart ${LAST}s"
    wait_for "container Ready again, back in the Service" victim_ready
    RECOVERY=$LAST
    DETAIL="$DETAIL; Ready ${RECOVERY}s; same pod name, RESTARTS=$(pod_restarts "$VICTIM")" ;;
  not-ready)
    say "POST /chaos/not-ready to $VICTIM"
    T0=$(now); chaos_post "$VICTIM" not-ready
    wait_for "pod removed from the Service endpoints" out_of_service
    OUT=$LAST
    say "holding 10 s: traffic goes to the other pods, RESTARTS stays $(pod_restarts "$VICTIM")"
    sleep 10
    say "POST /chaos/recover to $VICTIM"
    T0=$(now); chaos_post "$VICTIM" recover
    wait_for "pod back in the Service" in_service
    RECOVERY=$LAST
    DETAIL="out ${OUT}s; back ${RECOVERY}s after recover; RESTARTS=$(pod_restarts "$VICTIM")" ;;
esac

stop_load
echo
echo "${BOLD}${GREEN}Recovered in ${RECOVERY} s${RESET}${DETAIL:+  ($DETAIL)}"
[ "$LOAD" = 1 ] && {
  color=$GREEN; [ "$FAILED" -gt 0 ] && color=$RED
  echo "${BOLD}Requests: $SENT sent, ${color}$FAILED failed${RESET}"
}
[ -n "$CSV" ] && echo "$(date -Iseconds),$SCENARIO,$RECOVERY,\"$DETAIL\",${SENT:-},${FAILED:-}" >>"$CSV"
exit 0
