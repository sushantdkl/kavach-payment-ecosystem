"""Run the platform on a local kind cluster of its own.

    python scripts/cluster.py up      build, create the cluster, deploy
    python scripts/cluster.py down    delete the cluster and everything in it

Secrets are generated on first use and exist only inside the cluster. The kubeconfig is written to
`kubeconfig-local`, which git ignores, so your own kubectl settings are not changed.
Needs docker and kubectl. kind is read from .tools/kind.exe, from PATH, or from the KIND variable.
"""

import json
import os
import secrets
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLUSTER = "kavach-pay"
NAMESPACE = "kavach-pay"
IMAGE = "kavach-pay/auth:0.1.0"
LOCAL_KIND = ROOT / ".tools" / "kind.exe"
KIND = os.environ.get("KIND") or (str(LOCAL_KIND) if LOCAL_KIND.exists() else "kind")
CONFIG = ROOT / "kubeconfig-local"


def run(*command: str, stdin: str | None = None, quiet: bool = False) -> str:
    done = subprocess.run(
        command, cwd=ROOT, input=stdin, text=True, encoding="utf-8", capture_output=quiet
    )
    if done.returncode and not quiet:
        sys.exit(f"failed: {' '.join(command[:4])} ...")
    return done.stdout if quiet and not done.returncode else ""


def kubectl(*args: str, **options) -> str:
    return run("kubectl", "--kubeconfig", str(CONFIG), "-n", NAMESPACE, *args, **options)


def secret(name: str, values: dict[str, str]) -> None:
    body = {"apiVersion": "v1", "kind": "Secret", "metadata": {"name": name}, "stringData": values}
    kubectl("create", "-f", "-", stdin=json.dumps(body))


def up() -> None:
    run("docker", "build", "-t", IMAGE, "backend/auth")
    if CLUSTER not in run(KIND, "get", "clusters", quiet=True).split():
        run(KIND, "create", "cluster", "--name", CLUSTER, "--kubeconfig", str(CONFIG))
    run(KIND, "load", "docker-image", IMAGE, "--name", CLUSTER)
    if not kubectl("get", "namespace", NAMESPACE, "-o", "name", quiet=True):
        kubectl("create", "namespace", NAMESPACE)
    # An existing database keeps its password, so existing secrets are left alone.
    if not kubectl("get", "secret", "auth", "-o", "name", quiet=True):
        password = secrets.token_urlsafe(24)
        key = run("docker", "run", "--rm", IMAGE, "generate-key", quiet=True)
        if "PRIVATE KEY" not in key:
            sys.exit("failed: could not generate a signing key")
        url = f"postgresql://kavach:{password}@postgres:5432/kavach"
        kubectl("delete", "secret", "postgres", "--ignore-not-found")
        secret("postgres", {"password": password})
        secret("auth", {"DATABASE_URL": url, "JWT_PRIVATE_KEY": key})
    kubectl("apply", "-f", "infrastructure/k8s/00-postgres.yaml")
    kubectl("rollout", "status", "statefulset/postgres", "--timeout=300s")
    kubectl("delete", "job", "auth-migrate", "--ignore-not-found")
    kubectl("apply", "-f", "infrastructure/k8s/10-auth-migrate.yaml")
    kubectl("wait", "--for=condition=complete", "job/auth-migrate", "--timeout=120s")
    kubectl("apply", "-f", "infrastructure/k8s/20-auth.yaml")
    kubectl("rollout", "status", "deployment/auth", "--timeout=180s")
    print(f"\nkubectl --kubeconfig kubeconfig-local -n {NAMESPACE} port-forward svc/auth 8000 9000")


def down() -> None:
    run(KIND, "delete", "cluster", "--name", CLUSTER, "--kubeconfig", str(CONFIG))
    CONFIG.unlink(missing_ok=True)


if __name__ == "__main__":
    actions = {"up": up, "down": down}
    if len(sys.argv) != 2 or sys.argv[1] not in actions:
        sys.exit(__doc__)
    actions[sys.argv[1]]()
