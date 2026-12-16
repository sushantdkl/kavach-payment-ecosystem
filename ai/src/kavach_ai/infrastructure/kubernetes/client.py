"""The few Kubernetes calls Kavach is allowed to make (infrastructure/kubernetes/40-kavach.yaml)."""

from datetime import datetime
from pathlib import Path

import httpx

from ...application.ports import Pod, Workload

ACCOUNT = Path("/var/run/secrets/kubernetes.io/serviceaccount")


def _time(text: str | None) -> datetime | None:
    return datetime.fromisoformat(text) if text else None


def cores(quantity: str) -> float:
    """250m is 0.25 cores and 2 is 2 cores."""
    return float(quantity[:-1]) / 1000 if quantity.endswith("m") else float(quantity)


def read_pod(item: dict) -> Pod:
    status = item["status"]
    ready = next((c for c in status.get("conditions", []) if c["type"] == "Ready"), None)
    is_ready = bool(ready and ready["status"] == "True")
    return Pod(
        name=item["metadata"]["name"],
        address=status.get("podIP"),
        ready=is_ready,
        created_at=datetime.fromisoformat(item["metadata"]["creationTimestamp"]),
        ready_at=_time(ready.get("lastTransitionTime")) if is_ready else None,
        leaving="deletionTimestamp" in item["metadata"],
    )


class KubernetesCluster:
    def __init__(self, http: httpx.AsyncClient, namespace: str) -> None:
        """`http` already knows the server's address and certificate."""
        self._http, self._namespace = http, namespace

    async def _call(self, method: str, path: str, **options) -> dict:
        # Kubernetes renews the token file, so it is read again for every call.
        headers = {"Authorization": f"Bearer {(ACCOUNT / 'token').read_text()}"}
        headers |= options.pop("headers", {})
        reply = await self._http.request(method, path, headers=headers, timeout=3, **options)
        reply.raise_for_status()
        return reply.json()

    async def workload(self, service: str) -> Workload:
        apps = f"/apis/apps/v1/namespaces/{self._namespace}/deployments/{service}"
        deployment = await self._call("GET", apps)
        pods = await self._call(
            "GET",
            f"/api/v1/namespaces/{self._namespace}/pods",
            params={"labelSelector": f"app={service}"},
        )
        box = deployment["spec"]["template"]["spec"]["containers"][0]
        return Workload(
            wanted=deployment["spec"]["replicas"],
            pods=tuple(read_pod(p) for p in pods["items"]),
            cpu_limit=cores(box["resources"]["limits"]["cpu"]),
        )

    async def scale(self, service: str, replicas: int) -> None:
        await self._call(
            "PATCH",
            f"/apis/apps/v1/namespaces/{self._namespace}/deployments/{service}/scale",
            json={"spec": {"replicas": replicas}},
            headers={"Content-Type": "application/merge-patch+json"},
        )

    async def other_scalers(self) -> set[str]:
        path = f"/apis/autoscaling/v2/namespaces/{self._namespace}/horizontalpodautoscalers"
        found = await self._call("GET", path)
        return {item["spec"]["scaleTargetRef"]["name"] for item in found["items"]}

    async def events(self) -> list[dict]:
        """Return only workload metadata. Event messages can include private details."""
        path = f"/api/v1/namespaces/{self._namespace}/events"
        rows = []
        params = {"limit": "500"}
        while True:
            page = await self._call("GET", path, params=params)
            for item in page["items"]:
                target = item.get("involvedObject", {})
                name = target.get("name", "")
                if target.get("kind") not in {
                    "Deployment",
                    "ReplicaSet",
                    "Pod",
                    "HorizontalPodAutoscaler",
                }:
                    continue
                if not name.startswith(("backend-auth", "backend-payments")):
                    continue
                at = (item.get("series") or {}).get("lastObservedTime") or item.get("lastTimestamp")
                rows.append(
                    {
                        "id": item["metadata"]["uid"],
                        "at": at or item.get("eventTime") or item["metadata"]["creationTimestamp"],
                        "object": name,
                        "kind": target["kind"],
                        "reason": item.get("reason") or "Unknown",
                        "type": item.get("type") or "Unknown",
                        "count": (item.get("series") or {}).get("count") or item.get("count", 1),
                    }
                )
            cursor = page["metadata"].get("continue")
            if not cursor:
                break
            params["continue"] = cursor
        return sorted(rows, key=lambda e: e["at"], reverse=True)[:100]
