# KubeHeal

**Demonstrating Kubernetes Self-Healing with ReplicaSets, Health Probes and Ansible-Provisioned Monitoring**

> DevOps PBL · Project 29 · Group MCA-G16

Kill a pod, and Kubernetes notices and brings it back while traffic keeps flowing. This repo contains a small
FastAPI service packaged with Docker, deployed to Kubernetes with a ReplicaSet and liveness and readiness probes,
provisioned (with Prometheus, Grafana and Jenkins) by Ansible, and shipped through Jenkins + GitHub Actions.

- Docker image: [`sl1ngsh0t/kubeheal`](https://hub.docker.com/r/sl1ngsh0t/kubeheal)

> 🚧 Work in progress. See [docs/PLAN.md](docs/PLAN.md).

## Quick start

_To be filled in as each phase lands (prerequisites → `ansible-playbook ansible/site.yml` → demo)._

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
