#!/usr/bin/env python3
"""Generate monitoring/dashboards/kubeheal.json (the Grafana dashboard). Edit here, then re-run."""

import json
import pathlib

DS = {"type": "prometheus", "uid": "${datasource}"}
NS = 'namespace="kubeheal"'
APP_PODS = NS + ',pod!~"kubeheal-rs-demo.*"'  # exclude the concept-demo ReplicaSet
panels = []


def add(kind, title, targets, x, y, w, h, **extra):
    panels.append(
        {
            "id": len(panels) + 1,
            "type": kind,
            "title": title,
            "datasource": DS,
            "gridPos": {"x": x, "y": y, "w": w, "h": h},
            "targets": [
                {"refId": chr(65 + i), "expr": e, "legendFormat": legend, "datasource": DS}
                for i, (e, legend) in enumerate(targets)
            ],
            **extra,
        }
    )


def thresholds(*steps):
    return {"mode": "absolute", "steps": [{"color": c, "value": v} for v, c in steps]}


stat_opts = {"options": {"colorMode": "background", "graphMode": "area", "reduceOptions": {"calcs": ["lastNotNull"]}}}

# Row 1: headline numbers
add("stat", "Ready pods", [(f'sum(kube_deployment_status_replicas_ready{{{NS},deployment="kubeheal"}})', "ready")],
    0, 0, 6, 5, fieldConfig={"defaults": {"thresholds": thresholds((None, "red"), (2, "orange"), (3, "green"))}}, **stat_opts)
add("stat", "Desired replicas", [(f'sum(kube_deployment_spec_replicas{{{NS},deployment="kubeheal"}})', "desired")],
    6, 0, 6, 5, fieldConfig={"defaults": {"thresholds": thresholds((None, "blue"))}}, **stat_opts)
add("stat", "Container restarts (total)", [(f"sum(kube_pod_container_status_restarts_total{{{APP_PODS}}})", "restarts")],
    12, 0, 6, 5, fieldConfig={"defaults": {"thresholds": thresholds((None, "green"), (1, "orange"))}}, **stat_opts)
add("stat", "Failed user requests (5 min)",
    [(f'sum(increase(kubeheal_http_requests_total{{{NS},path="/",status!~"2.."}}[5m])) or vector(0)', "failed")],
    18, 0, 6, 5, fieldConfig={"defaults": {"decimals": 0, "thresholds": thresholds((None, "green"), (1, "red"))}}, **stat_opts)

# Row 2: the self-healing picture
add("timeseries", "Ready vs desired pods (the ReplicaSet at work)",
    [(f'sum(kube_deployment_status_replicas_ready{{{NS},deployment="kubeheal"}})', "ready"),
     (f'sum(kube_deployment_spec_replicas{{{NS},deployment="kubeheal"}})', "desired")],
    0, 5, 12, 8, fieldConfig={"defaults": {"min": 0, "custom": {"lineInterpolation": "stepAfter", "lineWidth": 2}}})
add("state-timeline", "Pod readiness (per pod)",
    [(f'max by (pod) (kube_pod_status_ready{{{APP_PODS},condition="true"}})', "{{pod}}")],
    12, 5, 12, 8,
    fieldConfig={"defaults": {"mappings": [{"type": "value", "options": {
        "0": {"text": "NOT READY", "color": "red"}, "1": {"text": "READY", "color": "green"}}}]}},
    options={"showValue": "never", "mergeValues": True})

# Row 3: traffic
add("timeseries", "Requests/s to GET / by pod (who is serving)",
    [(f'sum by (pod) (rate(kubeheal_http_requests_total{{{NS},path="/"}}[30s]))', "{{pod}}")],
    0, 13, 12, 8, fieldConfig={"defaults": {"unit": "reqps", "custom": {"stacking": {"mode": "normal"}, "fillOpacity": 30}}})
add("timeseries", "Non-2xx responses/s (incl. failing probes)",
    [(f'sum by (pod, path, status) (rate(kubeheal_http_requests_total{{{NS},status!~"2.."}}[30s]))', "{{pod}} {{path}} {{status}}")],
    12, 13, 12, 8, fieldConfig={"defaults": {"unit": "reqps"}})

# Row 4: restarts and age
add("timeseries", "Container restarts by pod (liveness / crash)",
    [(f"max by (pod) (kube_pod_container_status_restarts_total{{{APP_PODS}}})", "{{pod}}")],
    0, 21, 12, 8, fieldConfig={"defaults": {"decimals": 0, "custom": {"lineInterpolation": "stepAfter"}}})
add("bargauge", "Pod age (a new pod = the ReplicaSet replaced one)",
    [(f"time() - max by (pod) (kube_pod_created{{{APP_PODS}}})", "{{pod}}")],
    12, 21, 12, 8, fieldConfig={"defaults": {"unit": "s", "min": 0}},
    options={"orientation": "horizontal", "displayMode": "basic", "reduceOptions": {"calcs": ["lastNotNull"]}})

dashboard = {
    "uid": "kubeheal",
    "title": "KubeHeal: self-healing",
    "tags": ["kubeheal"],
    "timezone": "browser",
    "refresh": "5s",
    "time": {"from": "now-15m", "to": "now"},
    "schemaVersion": 39,
    "templating": {"list": [{"name": "datasource", "type": "datasource", "query": "prometheus",
                             "label": "Data source", "current": {}, "hide": 0}]},
    "panels": panels,
}
out = pathlib.Path(__file__).resolve().parent.parent / "monitoring/dashboards/kubeheal.json"
out.write_text(json.dumps(dashboard, indent=2) + "\n")
print(f"wrote {out} ({len(panels)} panels)")
