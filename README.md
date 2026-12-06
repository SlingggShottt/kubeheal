# KubeHeal

**Demonstrating Kubernetes Self-Healing with ReplicaSets, Health Probes and Ansible-Provisioned Monitoring**

> DevOps PBL · Project 29 · Group MCA-G16

Kill a pod, and Kubernetes notices and brings it back while traffic keeps flowing. This repo contains a small
FastAPI service packaged with Docker, deployed to Kubernetes with a ReplicaSet and liveness and readiness probes,
provisioned (with Prometheus, Grafana and Jenkins) by Ansible, and shipped through Jenkins + GitHub Actions.

- Docker image: [`sl1ngsh0t/kubeheal`](https://hub.docker.com/r/sl1ngsh0t/kubeheal)

> 🚧 Work in progress. See [docs/PLAN.md](docs/PLAN.md).

## Quick start

Prerequisites: Docker, minikube, kubectl, Helm, Ansible (`uv tool install ansible-core --with kubernetes --with docker`
or `pipx install ansible-core && pipx inject ansible-core kubernetes docker`).

```bash
ansible-galaxy collection install -r ansible/requirements.yml
ansible-playbook ansible/site.yml                    # minikube, Prometheus + Grafana, the app
ansible-playbook ansible/site.yml --tags app         # just (re)deploy the app
ansible-playbook ansible/site.yml --tags chaos       # automated self-healing test (kills a pod, asserts recovery)
```

By default the app role builds the image from this checkout and loads it into minikube (`app_image_source=local`).
Use `-e app_image_source=registry` once Jenkins is pushing images to Docker Hub.

Watch it heal by hand:

```bash
kubectl -n kubeheal get pods -w                      # in one terminal
kubectl -n kubeheal delete pod <any kubeheal pod>    # in another
curl http://$(minikube ip):30080/                    # which pod answered
```

For local development without Kubernetes: `docker compose up --build`, then open http://localhost:8080/docs.

## Documentation

- [**Handoff: start here on a new laptop**](docs/HANDOFF.md)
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
