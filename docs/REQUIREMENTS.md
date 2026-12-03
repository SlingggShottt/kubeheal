# Course Requirements and Submission Checklist

Source: `docs/reference/pbl-req.md` (original brief) and `docs/reference/topic.png` (registration confirmation).
This project covers **Stage 3 only**.

## Project brief (#29)

> **Self-Healing Kubernetes Application.** Demonstrate Kubernetes self-healing.
> Docker: containerised application. Kubernetes: ReplicaSet, liveness/readiness probes.
> Ansible: deploy monitoring/test environment.
> Demonstration: Kill Pod → Kubernetes detects failure → New Pod automatically created.

## Stage 3: Action & Implementation (15 marks, due **15 Dec 2026**, CO2–CO4)

What the brief asks for:

- Commit code to GitHub, build the Docker image, push it to a registry, and have an automated pipeline
  (Jenkins or equivalent) that builds and deploys
- Deploy to a runtime environment (minikube)
- A live demo and a report: steps, commands, configuration files, troubleshooting

## Submission checklist

- [ ] Link to the public GitHub repository
- [ ] `Jenkinsfile` (+ `.github/workflows/ci.yml`)
- [ ] `Dockerfile`
- [ ] Deployment manifests (`k8s/`) and the Ansible playbooks (`ansible/`)
- [ ] Screenshots (`docs/screenshots/`). The demo itself is **live**, with no recording.
- [ ] **PDF report**: steps, commands, config files, troubleshooting, individual contributions
- [ ] Reflective note, ≤ 1 page: lessons learned and improvements
- [ ] Image on Docker Hub: https://hub.docker.com/r/sl1ngsh0t/kubeheal

## Evaluation focus

Individual learning outcomes · contribution (team of 3, so state who did what) · correctness of implementation ·
demo and presentation skills · report quality, including **reproducible steps**.
