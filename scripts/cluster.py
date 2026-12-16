"""Run the whole system on a local Kubernetes cluster of its own.

    python scripts/cluster.py up        build, create the cluster, deploy (safe to run again)
    python scripts/cluster.py status    show pods and addresses
    python scripts/cluster.py backup    save both databases to data/backups
    python scripts/cluster.py down      delete the cluster AND ITS DATA

Secrets are generated on first use and exist only inside the cluster. The kubeconfig is written to
`kubeconfig-local`, which git ignores, so your own kubectl settings are not changed.
Needs docker and kubectl. kind is read from .tools/kind.exe, from PATH, or from the KIND variable.
"""

import json
import os
import secrets
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "kavach-pay"  # of the cluster and of the namespace
VERSION = "0.2.0"
PARTS = {"backend": "backend", "ai": "ai", "frontend": "frontend"}
LOCAL_KIND = ROOT / ".tools" / "kind.exe"
KIND = os.environ.get("KIND") or (str(LOCAL_KIND) if LOCAL_KIND.exists() else "kind")
CONFIG = ROOT / "kubeconfig-local"
KUBERNETES = ROOT / "infrastructure" / "kubernetes"
METRICS_SERVER = (
    "https://github.com/kubernetes-sigs/metrics-server/releases/download/v0.8.0/components.yaml"
)


def run(*command: str, stdin: str | None = None, quiet: bool = False) -> str:
    done = subprocess.run(
        command, cwd=ROOT, input=stdin, text=True, encoding="utf-8", capture_output=quiet
    )
    if done.returncode and not quiet:
        sys.exit(f"failed: {' '.join(command[:6])} ...")
    return done.stdout if quiet and not done.returncode else ""


def kubectl(*args: str, **options) -> str:
    return run("kubectl", "--kubeconfig", str(CONFIG), "-n", NAME, *args, **options)


def secret(name: str, values: dict[str, str]) -> None:
    body = {"apiVersion": "v1", "kind": "Secret", "metadata": {"name": name}, "stringData": values}
    kubectl("create", "-f", "-", stdin=json.dumps(body))


def make_secrets() -> None:
    """An existing database keeps its passwords, so existing secrets are left alone."""
    if kubectl("get", "secret", "ai-service-token", "-o", "name", quiet=True):
        add_pin_key()
        return
    owner, pay, ai = (secrets.token_hex(24) for _ in range(3))
    image = f"{NAME}/backend:{VERSION}"
    key = run("docker", "run", "--rm", image, "generate-key", quiet=True)
    if "PRIVATE KEY" not in key:
        sys.exit("failed: could not generate a signing key")
    address = "postgresql://{}:{}@postgres:5432/{}".format
    secret("postgres", {"password": owner})
    for part, database, password in (
        ("backend", "kavach_pay_db", pay),
        ("ai", "kavach_ai_db", ai),
    ):
        url = address("kavach_owner", owner, database)
        secret(f"{part}-owner", {"ADMIN_DATABASE_URL": url, "APP_DATABASE_PASSWORD": password})
    secret(
        "backend",
        {
            "DATABASE_URL": address("kavach_pay_app", pay, "kavach_pay_db"),
            "JWT_PRIVATE_KEY": key,
            "WEBHOOK_KEY": secrets.token_hex(32),
            "PIN_KEY": secrets.token_hex(32),
        },
    )
    secret("ai", {"DATABASE_URL": address("kavach_ai_app", ai, "kavach_ai_db")})
    secret("ai-service-token", {"token": secrets.token_hex(32)})


def add_pin_key() -> None:
    """Clusters from before the payment PIN have a secret without this key."""
    found = json.loads(kubectl("get", "secret", "backend", "-o", "json", quiet=True))
    if "PIN_KEY" not in found["data"]:
        found["stringData"] = {"PIN_KEY": secrets.token_hex(32)}
        kubectl("replace", "-f", "-", stdin=json.dumps(found))


def config_map(name: str, *files: str) -> None:
    sources = [f"--from-file={ROOT / 'infrastructure' / f}" for f in files]
    text = kubectl(
        "create", "configmap", name, *sources, "--dry-run=client", "-o", "yaml", quiet=True
    )
    kubectl("apply", "-f", "-", stdin=text)


def up() -> None:
    parts = {k: v for k, v in PARTS.items() if (ROOT / v / "Dockerfile").exists()}
    for part, folder in parts.items():
        run("docker", "build", "-q", "-t", f"{NAME}/{part}:{VERSION}", folder)
    if NAME not in run(KIND, "get", "clusters", quiet=True).split():
        config = str(KUBERNETES / "kind.yaml")
        run(
            KIND,
            "create",
            "cluster",
            "--name",
            NAME,
            "--kubeconfig",
            str(CONFIG),
            "--config",
            config,
        )
    for part in parts:
        run(KIND, "load", "docker-image", f"{NAME}/{part}:{VERSION}", "--name", NAME)
    if not kubectl("get", "namespace", NAME, "-o", "name", quiet=True):
        kubectl("create", "namespace", NAME)
    make_secrets()
    config_map("prometheus", "prometheus/prometheus.yml")

    # Needed by the HPA baseline. kind signs the kubelet's certificate itself.
    if not kubectl(
        "get", "deployment", "metrics-server", "-n", "kube-system", "-o", "name", quiet=True
    ):
        kubectl("apply", "-n", "kube-system", "-f", METRICS_SERVER)
        patch = [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/args/-",
                "value": "--kubelet-insecure-tls",
            }
        ]
        kubectl(
            "patch", "deployment", "metrics-server", "-n", "kube-system", "--type=json",
            "-p", json.dumps(patch),
        )  # fmt: skip

    kubectl("apply", "-f", str(KUBERNETES / "00-postgres.yaml"))
    kubectl("rollout", "status", "statefulset/postgres", "--timeout=300s")
    kubectl("delete", "job", "backend-migrate", "ai-migrate", "--ignore-not-found")
    kubectl("apply", "-f", str(KUBERNETES / "10-migrate.yaml"))
    for job in ("backend-migrate", "ai-migrate"):
        kubectl("wait", "--for=condition=complete", f"job/{job}", "--timeout=180s")
    for file in sorted(KUBERNETES.glob("[2-9]0-*.yaml")):
        kubectl("apply", "-f", str(file))
    names = kubectl("get", "deployments", "-o", "name", quiet=True).split()
    # An image with the same version can be new, so the pods are replaced.
    ours = [n for n in names if n.split("/")[1].split("-")[0] in parts]
    kubectl("rollout", "restart", *ours)
    for name in names:
        kubectl("rollout", "status", name, "--timeout=300s")
    status()


def status() -> None:
    kubectl("get", "pods", "-o", "wide")
    print("Website  http://localhost:8080\nKavach AI  http://localhost:8080/kavach")


def backup() -> None:
    folder = ROOT / "data" / "backups"
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    for database in ("kavach_pay_db", "kavach_ai_db"):
        path = folder / f"{database}-{stamp}.dump"
        command = ["kubectl", "--kubeconfig", str(CONFIG), "-n", NAME, "exec", "postgres-0", "--"]
        command += ["pg_dump", "-U", "kavach_owner", "-Fc", database]
        with path.open("wb") as file:
            if subprocess.run(command, stdout=file).returncode:
                sys.exit(f"failed: backup of {database}")
        print(f"{path}  {path.stat().st_size:,} bytes")


def down() -> None:
    run(KIND, "delete", "cluster", "--name", NAME, "--kubeconfig", str(CONFIG))
    CONFIG.unlink(missing_ok=True)


if __name__ == "__main__":
    actions = {"up": up, "status": status, "backup": backup, "down": down}
    if len(sys.argv) != 2 or sys.argv[1] not in actions:
        sys.exit(__doc__)
    actions[sys.argv[1]]()
