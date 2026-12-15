"""Start and watch experiments in the cluster.

python scripts/campaign.py start smoke costs             run these commands one after another
python scripts/campaign.py start collect BLOCKS=20       with settings, see experiments/__main__.py
python scripts/campaign.py staff                          after the first start: approves the shops
python scripts/campaign.py export                         results as JSON in data/results
python scripts/campaign.py logs | stop | status
"""

import json
import sys

from cluster import KIND, KUBERNETES, NAME, ROOT, VERSION, kubectl, run

JOB = "campaign"
IMAGE = f"{NAME}/experiments:{VERSION}"
STAFF = "customer99999@sandbox.example"


def start(arguments: list[str]) -> None:
    commands = [a for a in arguments if "=" not in a]
    settings = dict(a.split("=", 1) for a in arguments if "=" in a)
    if kubectl("get", "job", JOB, "-o", "jsonpath={.status.active}", quiet=True) == "1":
        sys.exit("A campaign is running. Stop it first.")
    run("docker", "build", "-q", "-t", IMAGE, "experiments")
    run(KIND, "load", "docker-image", IMAGE, "--name", NAME)
    kubectl("apply", "-f", str(KUBERNETES / "experiments.yaml"))
    kubectl("delete", "job", JOB, "--ignore-not-found")
    commit = run("git", "rev-parse", "HEAD", quiet=True).strip()
    if run("git", "status", "--porcelain", quiet=True).strip():
        commit += "-with-changes"
    settings |= {"GIT_COMMIT": commit, "DISK": "/data"}
    body = {
        "apiVersion": "batch/v1",
        "kind": "Job",
        "metadata": {"name": JOB},
        "spec": {
            "backoffLimit": 20,  # after a restart of the computer it goes on where it stopped
            "template": {
                "metadata": {"labels": {"app": JOB, "database": "allowed"}},
                "spec": {
                    "restartPolicy": "OnFailure",
                    "serviceAccountName": "experiments",
                    "securityContext": {"runAsNonRoot": True, "fsGroup": 10001},
                    "initContainers": [
                        {
                            "name": "own-disk",
                            "image": "postgres:17-alpine",
                            "command": ["chown", "10001:10001", "/data"],
                            "securityContext": {"runAsUser": 0, "runAsNonRoot": False},
                            "volumeMounts": [{"name": "data", "mountPath": "/data"}],
                        }
                    ],
                    "containers": [
                        {
                            "name": JOB,
                            "image": IMAGE,
                            "imagePullPolicy": "IfNotPresent",
                            "args": commands,
                            "envFrom": [{"secretRef": {"name": "ai"}}],
                            "env": [{"name": k, "value": v} for k, v in settings.items()],
                            "resources": {
                                "requests": {"cpu": "500m", "memory": "256Mi"},
                                "limits": {"memory": "1Gi"},
                            },
                            "volumeMounts": [{"name": "data", "mountPath": "/data"}],
                        }
                    ],
                    "volumes": [
                        {"name": "data", "persistentVolumeClaim": {"claimName": "experiments"}}
                    ],
                },
            },
        },
    }
    kubectl("create", "-f", "-", stdin=json.dumps(body))
    print("started; follow it with: python scripts/campaign.py logs")


def staff(email: str = STAFF) -> None:
    """Makes an existing account an administrator. By default the one that approves the shops of the
    experiments, which `start` creates."""
    command = ["python", "-m", "kavach_pay", "make-administrator", email]
    overrides = {
        "spec": {
            "containers": [
                {
                    "name": "staff",
                    "image": f"{NAME}/backend:{VERSION}",
                    "imagePullPolicy": "IfNotPresent",
                    "command": command,
                    "envFrom": [{"secretRef": {"name": "backend-owner"}}],
                }
            ]
        }
    }
    kubectl(
        "run", "staff", "--rm", "-i", "--restart=Never", f"--image={NAME}/backend:{VERSION}",
        "--labels=database=allowed", f"--overrides={json.dumps(overrides)}",
    )  # fmt: skip


def status() -> None:
    kubectl("get", "pods", "-l", f"app={JOB}")
    query = (
        "SELECT purpose, family, strategy, count(*) AS runs, count(*) FILTER (WHERE valid) AS valid,"
        " max(finished_at) AS last FROM kavach.runs GROUP BY 1, 2, 3 ORDER BY 1, 2, 3"
    )
    kubectl(
        "exec", "postgres-0", "--", "psql", "-U", "kavach_owner", "-d", "kavach_ai_db", "-c", query
    )


def export() -> None:
    """Runs, models and checks as JSON, for the report. Raw requests stay on the cluster's disk,
    because they are large; each run names its file and the hash of it."""
    folder = ROOT / "data" / "results"
    folder.mkdir(parents=True, exist_ok=True)
    tables = {
        "runs": "SELECT * FROM kavach.runs WHERE finished_at IS NOT NULL ORDER BY id",
        "weights": "SELECT * FROM kavach.weights ORDER BY service, endpoint",
        "capacities": "SELECT * FROM kavach.capacities ORDER BY id",
        "trainings": "SELECT * FROM kavach.trainings ORDER BY id",
        "models": "SELECT id, service, kind, algorithm, schema_version, horizon, state, trained_from,"
        " trained_to, windows, metrics, settings, sha256, created_at FROM kavach.models ORDER BY id",
    }
    for name, query in tables.items():
        text = kubectl(
            "exec", "postgres-0", "--", "psql", "-U", "kavach_owner", "-d", "kavach_ai_db", "-At",
            "-c", f"SELECT coalesce(json_agg(t), '[]') FROM ({query}) t", quiet=True,
        )  # fmt: skip
        if not text:
            sys.exit(f"could not read {name}")
        (folder / f"{name}.json").write_text(json.dumps(json.loads(text), indent=1), "utf-8")
        print(f"{name}: {len(json.loads(text))}")


if __name__ == "__main__":
    command, *rest = sys.argv[1:] or [""]
    if command == "start" and rest:
        start(rest)
    elif command == "logs":
        kubectl("logs", "-f", f"job/{JOB}", "--tail=40")
    elif command == "stop":
        kubectl("delete", "job", JOB, "--ignore-not-found")
    elif command == "export":
        export()
    elif command == "staff":
        staff()
    elif command == "status":
        status()
    else:
        sys.exit(__doc__)
