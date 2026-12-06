# Shared helpers for the demo scripts. Source it, don't run it.
# Override with env vars: NAMESPACE, PROFILE, APP_URL.
NAMESPACE=${NAMESPACE:-kubeheal}
PROFILE=${PROFILE:-minikube}
SELECTOR=app.kubernetes.io/instance=kubeheal
if [ -z "${APP_URL:-}" ]; then
  APP_URL="http://$(minikube -p "$PROFILE" ip):30080"
fi

if [ -t 1 ]; then
  BOLD=$'\e[1m' GREEN=$'\e[32m' RED=$'\e[31m' YELLOW=$'\e[33m' CYAN=$'\e[36m' RESET=$'\e[0m'
else
  BOLD='' GREEN='' RED='' YELLOW='' CYAN='' RESET=''
fi

kc() { kubectl -n "$NAMESPACE" "$@"; }

# Seconds since the epoch with milliseconds, for timing.
now() { date +%s.%3N; }
elapsed() { awk -v a="$1" -v b="$(now)" 'BEGIN { printf "%.1f", b - a }'; }

# "name ready restarts" for every app pod (ready = true/false), skipping terminating pods.
pod_table() {
  kc get pods -l "$SELECTOR" -o jsonpath='{range .items[*]}{.metadata.name} {.status.containerStatuses[0].ready} {.status.containerStatuses[0].restartCount} {.metadata.deletionTimestamp}{"\n"}{end}' 2>/dev/null \
    | awk 'NF == 3 { if ($2 == "") $2 = "false"; print }'
}
ready_count() { pod_table | awk '$2 == "true"' | wc -l; }
pod_ready() { kc get pod "$1" -o jsonpath='{.status.containerStatuses[0].ready}' 2>/dev/null; }
pod_restarts() { kc get pod "$1" -o jsonpath='{.status.containerStatuses[0].restartCount}' 2>/dev/null; }
pod_in_endpoints() {
  kc get endpointslices -l kubernetes.io/service-name=kubeheal \
    -o jsonpath='{range .items[*].endpoints[?(@.conditions.ready==true)]}{.targetRef.name}{"\n"}{end}' | grep -qx "$1"
}

# POST /chaos/<action> to one specific pod (not through the Service, which picks a random pod).
chaos_post() {
  kc exec "$1" -- python -c "
import urllib.request
try:
    urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:8080/chaos/$2', method='POST'), timeout=3)
except Exception:
    pass  # /chaos/crash kills the server before it can answer
" >/dev/null 2>&1 || true
}
