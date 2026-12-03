Plan for Experiential Learning (Conduction and Evaluation)
• Stage 1 - Understanding — 10 Marks (Deadline: 20th October 2026)
– Choose any one core DevOps concept (e.g., Docker image & container lifecycle, Dockerfile,

Docker Hub/registry, or basic Kubernetes object) and demonstrate a minimal working exam-
ple (single command or short script) that shows the concept in action (for example: ‘docker

run hello-world‘ or ‘kubectl get pods‘).

– Additionally, explain commonly used commands/methods associated with the chosen con-
cept (e.g., ‘docker build‘, ‘docker run‘, ‘docker ps‘, ‘docker commit‘, or ‘kubectl apply‘,

‘kubectl describe‘).

– Assessment focus: clarity of explanation, correct use of commands, and conceptual under-
standing.

– Mapped COs: CO1.
• Stage 2 - The Logic & CI/CD Design — 15 Marks (Deadline: 20th November 2026)
– Problem Definition — give a short requirement specification for a small service (for example:
a simple Node/Flask app) including expected inputs, outputs, and non-functional constraints
(size of image, startup time, environment variables, sustainability/maintainability).

– Draw and explain the complete CI/CD pipeline flow (block diagram) showing source con-
trol, build, test, image build, registry push, and deployment steps; indicate stages where

automated tests and quality checks run.
– Prepare skeleton artefacts required for the pipeline: a sample Dockerfile, a minimal
Jenkinsfile or pipeline YAML, and a sample docker-compose.yml or k8s manifest
(high-level only).
– Assessment focus: correctness and completeness of pipeline design, suitability of chosen
tools/steps, and rationale for decisions.
– Mapped COs: CO1, CO2, CO3.

05

• Stage 3 - Action & Implementation — 15 Marks (Deadline: 15th December 2026)
– Implement the planned pipeline for the chosen small service: commit code to a repo (GitHub),

create and build the Docker image, push to a registry (Docker Hub/GitHub Container Reg-
istry), and create a simple automated pipeline (Jenkins job or equivalent) that builds and

(optionally) deploys.
– Demonstrate deployment of the built image to a runtime environment (local Docker, Docker
Compose, or a single-node Kubernetes cluster such as Minikube/k3s). Provide a short demo
video or live demonstration and submit a report describing steps, commands, configuration
files, and any troubleshooting performed.
– Evaluation will consider individual learning outcomes, contribution to the work (if done in
teams), correctness of implementation, demo & presentation skills, and the quality of the
submitted report (including reproducible steps).

– Submission checklist: link to repository, Jenkinsfile (or pipeline config), Dockerfile, de-
ployment manifest (if any), demo recording or screenshots, and a short reflective note (≤ 1

page) describing lessons learned and improvements.
– Mapped COs: CO2, CO3, CO4.

Faculty In-charge
A Section − Dr. Deepika K