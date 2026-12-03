# KubeHeal

**Demonstrating Kubernetes Self-Healing with ReplicaSets, Health Probes and Ansible-Provisioned Monitoring**

> DevOps PBL · Project 29 · Group MCA-G16

Kill a pod, and Kubernetes notices and brings it back while traffic keeps flowing. This repo contains a small
FastAPI service packaged with Docker, deployed to Kubernetes with a ReplicaSet and liveness and readiness probes,
provisioned (with Prometheus, Grafana and Jenkins) by Ansible, and shipped through Jenkins + GitHub Actions.

- Docker image: [`sl1ngsh0t/kubeheal`](https://hub.docker.com/r/sl1ngsh0t/kubeheal)

> 🚧 Work in progress. See [docs/PLAN.md](docs/PLAN.md).

## Quick start

_The one-command Ansible setup lands in Phase 3. Until then:_

```bash
# 1. Run the app locally
docker compose up --build              # http://localhost:8080/  and  /docs

# 2. Deploy to minikube. The manifests expect the image tag in k8s/kustomization.yaml.
#    Once that tag is on Docker Hub, skip the build + load lines.
minikube start --driver=docker --memory=4096 --cpus=4
SHA=$(grep newTag k8s/kustomization.yaml | cut -d'"' -f2)
docker build --build-arg APP_VERSION=$SHA -t docker.io/sl1ngsh0t/kubeheal:$SHA .
minikube image load docker.io/sl1ngsh0t/kubeheal:$SHA
kubectl apply -k k8s/
kubectl -n kubeheal rollout status deploy/kubeheal
curl http://$(minikube ip):30080/

# 3. Watch it heal
kubectl -n kubeheal get pods -w                      # in one terminal
kubectl -n kubeheal delete pod <any kubeheal pod>    # in another
```

## Documentation

- [Plan & timeline](docs/PLAN.md)
- [Requirement specification](docs/SPEC.md)
- [Architecture & CI/CD design](docs/ARCHITECTURE.md)
- [Demo script](docs/DEMO_SCRIPT.md)
- [Measured results](docs/RESULTS.md)
- [Troubleshooting log](docs/TROUBLESHOOTING.md)

## Team

| Name | USN | Area |
|------|-----|------|
|  |  | App, Dockerfile, tests |
|  |  | Kubernetes, Ansible, monitoring |
|  |  | Jenkins, GitHub Actions, report |
