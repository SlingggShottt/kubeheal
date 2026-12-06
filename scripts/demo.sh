#!/usr/bin/env bash
# Guided live demo (docs/DEMO_SCRIPT.md). Pauses before each step: press Enter to run it.
# Run it in pane C, with these in the other panes:
#   A: kubectl -n kubeheal get pods -o wide -w
#   B: ./scripts/load-test.sh
#
#   ./scripts/demo.sh            # interactive
#   ./scripts/demo.sh --auto     # no pauses (rehearsal / smoke test of the demo itself)
#   ./scripts/demo.sh --from 4   # start at step 4
set -uo pipefail
cd "$(dirname "$0")" && . ./common.sh

AUTO=0 FROM=1
while [ $# -gt 0 ]; do
  case $1 in
    --auto) AUTO=1 ;;
    --from) FROM=$2; shift ;;
    *) sed -n '2,10p' "$0"; exit 2 ;;
  esac
  shift
done

STEP=0
step() {   # step "title" "what to say"
  STEP=$((STEP + 1))
  [ "$STEP" -lt "$FROM" ] && return 1
  echo
  echo "${BOLD}${YELLOW}━━ Step $STEP: $1 ━━${RESET}"
  echo "${CYAN}Say:${RESET} $2"
  if [ "$AUTO" = 0 ]; then read -rp "${BOLD}[Enter] to run, s to skip ${RESET}" k; [ "$k" = s ] && return 1; fi
  return 0
}
run() { echo "${BOLD}\$ $*${RESET}"; "$@"; }

GRAFANA="http://$(minikube -p "$PROFILE" ip):30300"

echo "${BOLD}KubeHeal live demo${RESET}  app: $APP_URL  Grafana: $GRAFANA  Jenkins: http://localhost:8090"
[ "$(ready_count)" -eq 3 ] || echo "${RED}Warning: $(ready_count)/3 pods Ready. Wait before starting.${RESET}"

if step "The app and who answers" \
  "Three replicas behind one Service. Each response says which pod answered."; then
  for _ in 1 2 3 4 5 6; do curl -s "$APP_URL/"; echo; done
fi

if step "Deployment → ReplicaSet → Pods" \
  "The Deployment owns a ReplicaSet whose only job is to keep exactly 3 pods running."; then
  run kc get deploy,rs,pods -o wide
fi

if step "D1: kill a pod (the brief's main demo)" \
  "I delete a pod. Pane A: Terminating, then a NEW pod name appears. Pane B: requests keep succeeding."; then
  run ./chaos-kill-pod.sh pod --no-load
fi

if step "D3: the app is alive but broken" \
  "Liveness fails 3 times (every 5 s), the kubelet restarts the container. Same pod name, RESTARTS +1."; then
  run ./chaos-kill-pod.sh unhealthy --no-load
  victim=$(pod_table | sort -k3 -nr | head -1 | awk '{print $1}')
  echo; run kc describe pod "$victim" | sed -n '/^Events:/,$p' | grep -E 'Unhealthy|Killing|Started|Events' | tail -6
fi

if step "D4: temporarily overloaded (readiness only)" \
  "Readiness only removes the pod from the Service. No restart. The other pods take the traffic."; then
  run ./chaos-kill-pod.sh not-ready --no-load
  run kc get endpointslices -l kubernetes.io/service-name=kubeheal
fi

if step "D2: the process crashes" \
  "The process exits. restartPolicy Always: the kubelet restarts it in the same pod within seconds."; then
  run ./chaos-kill-pod.sh crash --no-load
fi

if step "Grafana" \
  "The same events as Prometheus saw them: ready pods dipping and recovering, restarts, the new pod's age."; then
  echo "Open ${BOLD}$GRAFANA${RESET} → dashboard \"KubeHeal: self-healing\" (5 s refresh)"
fi

if step "Results" "Measured over 3 runs per scenario: see the table."; then
  awk '/^## /{p = /^## Self-healing demos/} p' ../docs/RESULTS.md
fi

if step "Automated self-healing test (Ansible)" \
  "The same check, automated: it asserts recovery under 30 s with zero failed requests."; then
  (cd .. && run ansible-playbook ansible/site.yml --tags chaos | grep -E 'PASS:|FAILED!|Recovery:|Requests:')
fi

echo; echo "${BOLD}${GREEN}Demo complete.${RESET}"
