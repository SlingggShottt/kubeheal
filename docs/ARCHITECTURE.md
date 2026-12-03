# Architecture

## 1. CI/CD pipeline

```mermaid
flowchart LR
    Dev[Developer] -->|git push| GH[(GitHub repo<br/>public)]
    GH -->|on push / PR| GA["GitHub Actions<br/>ruff · hadolint · pytest"]
    GH -->|Poll SCM every 2 min| J[Jenkins :8090]
    subgraph Jenkins pipeline
        direction LR
        C[Checkout] --> L["Lint<br/>ruff · hadolint"]
        L --> T["Unit tests<br/>pytest"]
        T --> B["Docker build<br/>tag :sha"]
        B --> P[Push]
        P --> D["Deploy<br/>kubectl set image"]
        D --> R["rollout status<br/>+ smoke test"]
    end
    J --> C
    P -->|":sha, :latest"| DH[(Docker Hub<br/>sl1ngsh0t/kubeheal)]
    D --> K8s[minikube]
    DH -->|image pull| K8s
```

**Quality gates:** GitHub Actions gives fast feedback on every push and PR. Inside Jenkins, failing Lint or
Test stops the build, so nothing that fails them ever reaches Docker Hub. `rollout status` fails the build if
the new pods never become Ready. Kubernetes keeps the old ReplicaSet serving, so a bad deploy cannot take the
app down.

## 2. Runtime and self-healing loop

```mermaid
flowchart TB
    subgraph minikube
        subgraph ns-app [namespace: kubeheal]
            DEP[Deployment kubeheal<br/>replicas: 3] --> RS[ReplicaSet]
            RS --> P1[Pod 1]
            RS --> P2[Pod 2]
            RS --> P3[Pod 3]
            SVC[Service NodePort 30080] -.ready pods only.-> P1 & P2 & P3
        end
        subgraph ns-mon [namespace: monitoring]
            PROM[Prometheus] --> GRAF[Grafana]
            KSM[kube-state-metrics] --> PROM
        end
        KL[kubelet] -->|liveness /healthz<br/>readiness /readyz| P1 & P2 & P3
        CM[controller-manager<br/>ReplicaSet controller] -->|watch & reconcile| RS
    end
    PROM -->|scrape /metrics| P1 & P2 & P3
    ANS[Ansible playbook] -->|provisions| minikube
    ANS -->|starts| JEN[Jenkins container]
```

### Who heals what

| Failure | Detected by | Action | Pod name changes? |
|---------|-------------|--------|-------------------|
| Pod deleted or evicted | ReplicaSet controller (observed 2 ≠ desired 3) | Creates a new Pod | **Yes** |
| Process exits | kubelet (container state) | Restarts the container (`restartPolicy: Always`, backoff) | No, `RESTARTS` +1 |
| Process hung or unhealthy | kubelet liveness probe | Kills and restarts the container | No, `RESTARTS` +1 |
| Pod not ready | kubelet readiness probe → EndpointSlice controller | Removes the pod from Service endpoints | No, and no restart |

### The reconciliation loop (talking point for the viva)

```mermaid
sequenceDiagram
    participant U as kubectl delete pod
    participant API as API server
    participant RSC as ReplicaSet controller
    participant SCH as Scheduler
    participant KL as kubelet
    U->>API: DELETE pod kubeheal-abc
    API-->>RSC: watch event: pod deleted
    RSC->>RSC: desired=3, actual=2
    RSC->>API: CREATE pod kubeheal-xyz
    API-->>SCH: unscheduled pod
    SCH->>API: bind to node minikube
    API-->>KL: pod assigned
    KL->>KL: pull image, start container
    KL->>KL: readiness /readyz → 200
    KL->>API: pod Ready ✔ (3/3)
```

## 3. Ansible provisioning

```
site.yml
 ├─ role: cluster      → minikube start, addons (metrics-server), namespaces
 ├─ role: monitoring   → helm repo add + install kube-prometheus-stack (trimmed values), dashboard ConfigMap
 ├─ role: jenkins      → build jenkins/Dockerfile, run the container on :8090 (host network, kube + docker mounts)
 ├─ role: app          → apply k8s/*.yaml, wait for rollout
 └─ role: chaos_test   → delete a random pod, poll until ready == 3, assert time < threshold   [tag: chaos]
```

## 4. Probe configuration (as deployed, `k8s/deployment.yaml`)

```yaml
startupProbe:            # gates liveness until the process answers at all (60 s budget)
  httpGet: { path: /healthz, port: http }
  periodSeconds: 2
  failureThreshold: 30
readinessProbe:          # "send me traffic?" -> removes the pod from the Service, never restarts
  httpGet: { path: /readyz, port: http }
  periodSeconds: 3
  failureThreshold: 1
livenessProbe:           # "is the process broken?" -> restart after 3 x 5 s
  httpGet: { path: /healthz, port: http }
  periodSeconds: 5
  failureThreshold: 3
lifecycle:
  preStop: { sleep: { seconds: 3 } }   # keep serving while the Service drops a deleted pod
```

Design notes:

- **Startup probe instead of `initialDelaySeconds`.** Python imports take ~7 s under the 250m CPU limit on a
  busy laptop. A fixed delay is either too short (liveness kills a pod that is still starting) or too long
  (a real hang goes unnoticed). The startup probe adapts.
- **`/readyz` also fails while unhealthy.** Readiness (3 s) then drains the pod long before liveness (15 s)
  restarts it, so no request hits a container that is being killed (D3: 7 failed requests → 0).
- **`preStop` sleep.** On pod deletion, endpoint removal and SIGTERM happen in parallel. The 3 s sleep lets
  kube-proxy stop routing to the pod before Uvicorn stops accepting connections (D1: 0 failed requests).
- **Rolling update with `maxUnavailable: 0`, `maxSurge: 1`.** A deploy never drops below 3 ready pods.
