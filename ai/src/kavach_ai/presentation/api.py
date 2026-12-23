"""ai-api: reports and operator commands. Only the website's server may call it, with a service
token. The website checks the person's role first and passes their account id for the event log."""

import hmac
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal, Protocol

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, model_validator


class Commands(Protocol):
    async def ask_training(self, service: str, trigger: str, actor: str) -> int | None: ...
    async def roll_back(self, service: str, kind: str, reason: str, actor: str) -> int | None: ...


class Change(BaseModel):
    """Only the fields that are sent are changed."""

    model_config = ConfigDict(extra="forbid")

    mode: Literal["off", "shadow", "active"] | None = None
    headroom: Annotated[float, Field(ge=0, le=0.5)] | Literal["adaptive"] | None = None
    anomaly_guard: bool | None = None
    smallest: int | None = Field(None, ge=1, le=50)
    largest: int | None = Field(None, ge=1, le=50)
    # A fixed number of pods, for a limited time so that nobody forgets it. 0 ends it.
    manual: int | None = Field(None, ge=0, le=50)
    manual_minutes: int = Field(30, ge=1, le=240)

    @model_validator(mode="after")
    def _something(self) -> "Change":
        if not self.model_fields_set - {"manual_minutes"}:
            raise ValueError("nothing to change")
        return self

    def columns(self) -> dict[str, Any]:
        sent = self.model_dump(exclude_unset=True, exclude={"manual_minutes"})
        found = {k: v for k, v in sent.items() if v is not None}
        if found.get("headroom") == "adaptive":
            found["headroom"] = None
        if "manual" in found:
            fixed = found["manual"] or None
            until = datetime.now(UTC) + timedelta(minutes=self.manual_minutes)
            found |= {"manual": fixed, "manual_until": until if fixed else None}
        return found


Actor = Annotated[str, Header(alias="X-Actor", min_length=1, max_length=64)]
Minutes = Annotated[int, Query(ge=1, le=7 * 24 * 60)]
Limit = Annotated[int, Query(ge=1, le=200)]
ManyRuns = Annotated[int, Query(ge=1, le=1000)]


def create_api(
    reports: Any,
    commands: Commands,
    token: str,
    invalid: type[Exception],
    cluster_events: Callable[[], Awaitable[list[dict]]] | None = None,
) -> FastAPI:
    """`invalid` is what the database raises when limits contradict each other."""
    app = FastAPI(title="Kavach AI", docs_url=None, redoc_url=None, openapi_url=None)

    def known_caller(authorization: Annotated[str, Header()] = "") -> None:
        if not hmac.compare_digest(authorization.encode(), f"Bearer {token}".encode()):
            raise HTTPException(401, "unknown caller")

    async def known(service: str) -> str:
        if service not in {s["name"] for s in await reports.services()}:
            raise HTTPException(404, "unknown service")
        return service

    Service = Annotated[str, Depends(known)]
    guarded = {"dependencies": [Depends(known_caller)]}

    @app.get("/livez")
    async def livez() -> dict:
        return {"status": "alive"}

    @app.get("/v1/services", **guarded)
    async def services() -> list[dict]:
        return await reports.services()

    @app.get("/v1/services/{service}/telemetry", **guarded)
    async def telemetry(service: Service, minutes: Minutes = 30) -> dict:
        return await reports.telemetry(service, minutes)

    @app.get("/v1/services/{service}/forecasts", **guarded)
    async def forecasts(service: Service, minutes: Minutes = 30) -> dict:
        points = await reports.forecasts(service, minutes)
        return {"accuracy": await reports.accuracy(service), "points": points}

    @app.get("/v1/services/{service}/decisions", **guarded)
    async def decisions(
        service: Service, before: int | None = None, limit: Limit = 50, changes: bool = False
    ) -> list[dict]:
        if changes:
            return await reports.changes(service, limit)
        return await reports.decisions(service, before, limit)

    @app.get("/v1/services/{service}/scalings", **guarded)
    async def scalings(service: Service, limit: Limit = 50) -> list[dict]:
        return await reports.scalings(service, limit)

    @app.get("/v1/services/{service}/models", **guarded)
    async def models(service: Service, limit: Limit = 20) -> list[dict]:
        return await reports.models(service, limit)

    @app.get("/v1/services/{service}/trainings", **guarded)
    async def trainings(service: Service, limit: Limit = 20) -> list[dict]:
        return await reports.trainings(service, limit)

    @app.get("/v1/services/{service}/training-status", **guarded)
    async def training_status(service: Service) -> dict:
        return await reports.training_status(service)

    @app.get("/v1/runs", **guarded)
    async def runs(purpose: str | None = None, limit: ManyRuns = 100) -> list[dict]:
        return await reports.runs(purpose, limit)

    @app.get("/v1/cluster-events", **guarded)
    async def workload_events() -> list[dict]:
        if cluster_events is None:
            raise HTTPException(503, "Kubernetes events unavailable")
        try:
            return await cluster_events()
        except (OSError, RuntimeError) as exc:
            raise HTTPException(503, "Kubernetes events unavailable") from exc

    @app.get("/v1/events", **guarded)
    async def events(limit: Limit = 50) -> list[dict]:
        return await reports.events(limit)

    @app.patch("/v1/services/{service}", status_code=204, **guarded)
    async def change(service: Service, body: Change, actor: Actor) -> None:
        try:
            await reports.change_service(actor, service, body.columns())
        except invalid as exc:
            raise HTTPException(422, "the limits contradict each other") from exc

    @app.post("/v1/services/{service}/trainings", status_code=202, **guarded)
    async def ask_training(service: Service, actor: Actor) -> dict:
        found = await commands.ask_training(service, "operator", actor)
        if found is None:
            raise HTTPException(409, "a training is already waiting or running")
        return {"id": found}

    @app.post("/v1/services/{service}/models/roll-back", **guarded)
    async def roll_back(
        service: Service, actor: Actor, kind: Literal["forecast", "anomaly"] = "forecast"
    ) -> dict:
        return {"model": await commands.roll_back(service, kind, "operator", actor)}

    return app
