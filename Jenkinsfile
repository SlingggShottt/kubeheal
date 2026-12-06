// KubeHeal delivery pipeline: Checkout → Lint → Test → Build → Push → Deploy → Smoke test.
// Runs in the Jenkins container started by the Ansible `jenkins` role (jenkins/Dockerfile).
// Lint and tests run in a throwaway python:3.12-slim container that shares this workspace
// (--volumes-from the Jenkins container), so the controller image needs no Python.

// Run a shell script in python:3.12-slim with this workspace mounted, as the Jenkins user
// (so the files it writes stay deletable). JENKINS_CONTAINER is set by the Ansible role.
def inPython(String script) {
  sh """docker run --rm --volumes-from "\$JENKINS_CONTAINER" -u "\$(id -u):\$(id -g)" \\
       -e HOME=/tmp -e PIP_CACHE_DIR="\$JENKINS_HOME/.cache/pip" -w "\$WORKSPACE" \\
       python:3.12-slim sh -ec '${script}'"""
}

pipeline {
  agent any

  options {
    timestamps()
    disableConcurrentBuilds()
    buildDiscarder(logRotator(numToKeepStr: '20'))
    timeout(time: 20, unit: 'MINUTES')
  }

  triggers {
    pollSCM('H/2 * * * *')   // GitHub webhooks cannot reach localhost
  }

  environment {
    IMAGE_REPO = 'docker.io/sl1ngsh0t/kubeheal'
    NAMESPACE  = 'kubeheal'
  }

  stages {
    stage('Checkout') {
      steps {
        checkout scm
        script {
          env.SHA   = sh(script: 'git rev-parse --short HEAD', returnStdout: true).trim()
          env.IMAGE = "${env.IMAGE_REPO}:${env.SHA}"
          currentBuild.description = "${env.SHA} (${env.IMAGE_SOURCE})"
        }
      }
    }

    stage('Lint') {
      steps {
        inPython('''
          python -m venv .venv-ci
          .venv-ci/bin/pip install -q --disable-pip-version-check -r app/requirements-dev.txt
          cd app && ../.venv-ci/bin/ruff check . && ../.venv-ci/bin/ruff format --check .
        ''')
        sh 'docker run --rm -i hadolint/hadolint:v2.15.1 < Dockerfile'
      }
    }

    stage('Test') {
      steps {
        inPython('cd app && ../.venv-ci/bin/pytest -q --junitxml=pytest-report.xml')
      }
      post {
        always { junit allowEmptyResults: true, testResults: 'app/pytest-report.xml' }
      }
    }

    stage('Build') {
      steps {
        sh 'docker build --build-arg APP_VERSION="$SHA" -t "$IMAGE" -t "$IMAGE_REPO:latest" .'
      }
    }

    stage('Push') {
      when { environment name: 'IMAGE_SOURCE', value: 'registry' }
      steps {
        withCredentials([usernamePassword(credentialsId: 'dockerhub-creds',
                                          usernameVariable: 'DH_USER', passwordVariable: 'DH_TOKEN')]) {
          sh '''
            echo "$DH_TOKEN" | docker login -u "$DH_USER" --password-stdin docker.io
            docker push "$IMAGE"
            docker push "$IMAGE_REPO:latest"
          '''
        }
      }
      post { always { sh 'docker logout docker.io || true' } }
    }

    stage('Load into minikube') {
      when { environment name: 'IMAGE_SOURCE', value: 'local' }
      steps {
        sh 'minikube image load "$IMAGE"'
      }
    }

    stage('Deploy') {
      steps {
        sh '''
          kubectl -n "$NAMESPACE" set image deploy/kubeheal kubeheal="$IMAGE"
          kubectl -n "$NAMESPACE" rollout status deploy/kubeheal --timeout=180s
        '''
      }
    }

    stage('Smoke test') {
      steps {
        sh '''
          NODE_IP=$(kubectl get nodes -o jsonpath='{.items[0].status.addresses[?(@.type=="InternalIP")].address}')
          for i in $(seq 1 30); do
            body=$(curl -fsS "http://$NODE_IP:30080/" || true)
            echo "$body"
            echo "$body" | grep -q "\\"version\\":\\"$SHA\\"" && exit 0
            sleep 2
          done
          echo "Service never answered with version $SHA" >&2
          exit 1
        '''
      }
    }
  }

  post {
    always {
      sh 'docker image prune -f >/dev/null || true'   // dangling layers from rebuilds; disk is tight
    }
  }
}
