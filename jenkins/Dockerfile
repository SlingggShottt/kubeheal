# Jenkins controller for KubeHeal: Jenkins LTS + docker CLI + kubectl + minikube, plugins and
# configuration baked in (Configuration as Code), so there is no setup wizard and no clicking.
# Built and started by the Ansible `jenkins` role:
#   --network host (port 8090), docker.sock, ~/.kube and ~/.minikube at the same absolute paths.
FROM jenkins/jenkins:lts-jdk21

ARG DOCKER_VERSION=29.5.3
ARG KUBECTL_VERSION=v1.37.0
ARG MINIKUBE_VERSION=v1.39.0

USER root
SHELL ["/bin/bash", "-o", "pipefail", "-c"]

# docker CLI only (the daemon is the host's, via the mounted socket)
RUN curl -fsSL "https://download.docker.com/linux/static/stable/x86_64/docker-${DOCKER_VERSION}.tgz" \
      | tar -xz -C /usr/local/bin --strip-components=1 docker/docker \
 && docker --version

# kubectl, checksum-verified, same minor version as the cluster
RUN curl -fsSLo /usr/local/bin/kubectl "https://dl.k8s.io/release/${KUBECTL_VERSION}/bin/linux/amd64/kubectl" \
 && echo "$(curl -fsSL "https://dl.k8s.io/release/${KUBECTL_VERSION}/bin/linux/amd64/kubectl.sha256")  /usr/local/bin/kubectl" | sha256sum -c - \
 && chmod 755 /usr/local/bin/kubectl

# minikube, only for `minikube image load` (deploying without a registry, IMAGE_SOURCE=local)
RUN curl -fsSLo /usr/local/bin/minikube "https://github.com/kubernetes/minikube/releases/download/${MINIKUBE_VERSION}/minikube-linux-amd64" \
 && echo "$(curl -fsSL "https://github.com/kubernetes/minikube/releases/download/${MINIKUBE_VERSION}/minikube-linux-amd64.sha256")  /usr/local/bin/minikube" | sha256sum -c - \
 && chmod 755 /usr/local/bin/minikube

USER jenkins

COPY --chown=jenkins:jenkins plugins.txt /usr/share/jenkins/ref/plugins.txt
RUN jenkins-plugin-cli --plugin-file /usr/share/jenkins/ref/plugins.txt

COPY --chown=jenkins:jenkins casc.yaml /usr/share/jenkins/casc.yaml
ENV CASC_JENKINS_CONFIG=/usr/share/jenkins/casc.yaml \
    JAVA_OPTS="-Djenkins.install.runSetupWizard=false -Xmx768m" \
    JENKINS_OPTS="--httpPort=8090"
