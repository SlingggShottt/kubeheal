"""Docker HEALTHCHECK: exit 0 if /healthz answers 200, else 1.

The slim base image has no curl, so this uses the standard library. Kubernetes
ignores Docker's HEALTHCHECK and uses the probes in k8s/deployment.yaml instead.
This file is for `docker run` and docker-compose.
"""

import os
import sys
import urllib.request

PORT = int(os.getenv("PORT", "8080"))
URL = f"http://127.0.0.1:{PORT}/healthz"


def main() -> int:
    try:
        with urllib.request.urlopen(URL, timeout=2) as resp:  # noqa: S310 (fixed http URL to localhost)
            return 0 if resp.status == 200 else 1
    except Exception:
        return 1


if __name__ == "__main__":
    sys.exit(main())
