"""All SQL that the controller and the trainer use. Reports for people are in reports.py."""

import hashlib
import json
from collections.abc import Sequence
from dataclasses import asdict
from datetime import datetime, timedelta
from typing import Any

import asyncpg

from ...application.ports import Model, Settings
from ...domain.entities import Window
from ...domain.statistics.percentiles import LatencySummary

WINDOW = """service, ended_at, seconds, arrivals, completed, refused, failed, load, latency,
    endpoints, ready, starting, wanted, cpu, throttled, memory, db_wait_ms, lost, unread"""
MODEL = """id, service, kind, algorithm, schema_version, horizon, trained_to, settings, metrics,
    file, sha256"""
# Windows that may teach a model: complete, with a pod ready, and from a valid collection run or
# from ordinary operation in which something arrived. An idle window outside every run holds no
# demand; counting it would retrain on silence. Needs `windows w LEFT JOIN runs r`.
TRAINABLE = """w.lost = 0 AND w.unread = 0 AND w.ready > 0
    AND ((w.run_id IS NULL AND w.arrivals > 0) OR (r.purpose = 'collection' AND r.valid))"""


async def _prepare(conn: asyncpg.Connection) -> None:
    await conn.set_type_codec(
        "jsonb", encoder=json.dumps, decoder=json.loads, schema="pg_catalog", format="text"
    )


async def connect(url: str, name: str, size: int = 4) -> asyncpg.Pool:
    return await asyncpg.create_pool(
        url,
        min_size=1,
        max_size=size,
        timeout=5,
        command_timeout=30,
        init=_prepare,
        server_settings={"application_name": name},
    )


def latency_out(summary: LatencySummary | None) -> dict | None:
    if summary is None:
        return None
    body = asdict(summary)
    body["percentiles"] = {f"{p:g}": v for p, v in summary.percentiles.items()}
    return body


def latency_in(body: dict | None) -> LatencySummary | None:
    if body is None:
        return None
    percentiles = {float(p): v for p, v in body["percentiles"].items()}
    return LatencySummary(**{**body, "percentiles": percentiles, "limited": tuple(body["limited"])})


def window_in(row: asyncpg.Record) -> Window:
    values = {k: row[k] for k in Window.__dataclass_fields__}
    return Window(**{**values, "latency": latency_in(row["latency"])})


class Store:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self.pool = pool

    async def add_service(self, name: str) -> None:
        await self.pool.execute(
            "INSERT INTO kavach.services (name) VALUES ($1) ON CONFLICT DO NOTHING", name
        )

    async def settings(self, service: str) -> Settings:
        row = await self.pool.fetchrow(
            """SELECT name, mode, headroom, anomaly_guard, smallest, largest, objective_ms,
                   CASE WHEN manual_until > now() THEN manual END AS manual,
                   (SELECT per_pod FROM kavach.capacities WHERE service = s.name
                    ORDER BY id DESC LIMIT 1) AS capacity,
                   (SELECT id FROM kavach.runs WHERE finished_at IS NULL
                    ORDER BY id DESC LIMIT 1) AS run_id
               FROM kavach.services s WHERE name = $1""",
            service,
        )
        weights = await self.pool.fetch(
            "SELECT endpoint, weight FROM kavach.weights WHERE service = $1", service
        )
        return Settings(**row, weights={w["endpoint"]: w["weight"] for w in weights})

    # Windows

    async def add_window(
        self, w: Window, shape: str, anomaly: float | None, unusual: bool, run_id: int | None
    ) -> None:
        values = [
            latency_out(w.latency) if name == "latency" else getattr(w, name)
            for name in WINDOW.replace("\n", "").replace(" ", "").split(",")
        ]
        await self.pool.execute(
            f"""INSERT INTO kavach.windows ({WINDOW}, shape, anomaly, unusual, run_id)
                VALUES ({", ".join(f"${i}" for i in range(1, 24))})""",  # noqa: S608 - fixed names
            *values,
            shape,
            anomaly,
            unusual,
            run_id,
        )

    async def recent_windows(self, service: str, count: int) -> list[Window]:
        rows = await self.pool.fetch(
            f"""SELECT {WINDOW} FROM kavach.windows WHERE service = $1
                ORDER BY ended_at DESC LIMIT $2""",  # noqa: S608
            service,
            count,
        )
        return [window_in(r) for r in reversed(rows)]

    async def training_windows(self, service: str) -> list[dict[str, Any]]:
        """Complete windows with their run, oldest first. Comparison runs are never included."""
        rows = await self.pool.fetch(
            f"""SELECT {WINDOW.replace("service", "w.service")}, w.run_id, w.unusual, r.family,
                    r.started_at, r.plan->'abnormal' AS abnormal
                FROM kavach.windows w LEFT JOIN kavach.runs r ON r.id = w.run_id
                WHERE w.service = $1 AND {TRAINABLE}
                ORDER BY w.ended_at""",  # noqa: S608
            service,
        )
        return [
            {
                "window": window_in(r),
                "run": r["run_id"],
                "family": r["family"] or "organic",
                "unusual": r["unusual"],
                "abnormal": any(
                    start <= (r["ended_at"] - r["started_at"]).total_seconds() <= end
                    for start, end in r["abnormal"] or ()
                ),
            }
            for r in rows
        ]

    # Forecasts

    async def add_forecast(
        self, service: str, made: datetime, due: datetime, model: int, demand: float, value: float
    ) -> None:
        await self.pool.execute(
            """INSERT INTO kavach.forecasts (service, made_at, due_at, model_id, demand, predicted)
               VALUES ($1, $2, $3, $4, $5, $6)""",
            service,
            made,
            due,
            model,
            demand,
            value,
        )

    async def set_actual(self, service: str, made: datetime, model: int, actual: float) -> None:
        await self.pool.execute(
            """UPDATE kavach.forecasts SET actual = $4
               WHERE service = $1 AND made_at = $2 AND model_id = $3""",
            service,
            made,
            model,
            actual,
        )

    async def checked_forecasts(self, model: int, count: int) -> list[asyncpg.Record]:
        rows = await self.pool.fetch(
            """SELECT demand, predicted, actual FROM kavach.forecasts
               WHERE model_id = $1 AND actual IS NOT NULL ORDER BY made_at DESC LIMIT $2""",
            model,
            count,
        )
        return rows[::-1]

    # Decisions

    async def add_decision(self, **values: Any) -> int:
        names = ", ".join(values)
        marks = ", ".join(f"${i}" for i in range(1, len(values) + 1))
        return await self.pool.fetchval(
            f"INSERT INTO kavach.decisions ({names}) VALUES ({marks}) RETURNING id",  # noqa: S608
            *values.values(),
        )

    async def add_scaling(
        self, service: str, decision: int | None, at: datetime, before: int, after: int
    ) -> int:
        return await self.pool.fetchval(
            """INSERT INTO kavach.scalings (service, decision_id, seen_at, before, after)
               VALUES ($1, $2, $3, $4, $5) RETURNING id""",
            service,
            decision,
            at,
            before,
            after,
        )

    async def finish_scaling(self, scaling: int, at: datetime, outcome: str, pods: list) -> None:
        await self.pool.execute(
            """UPDATE kavach.scalings SET settled_at = $2, outcome = $3, pods = $4
               WHERE id = $1 AND outcome IS NULL""",
            scaling,
            at,
            outcome,
            pods,
        )

    async def recent_changes(self, service: str, since: datetime) -> list[asyncpg.Record]:
        return await self.pool.fetch(
            """SELECT seen_at, after - before AS change FROM kavach.scalings
               WHERE service = $1 AND seen_at > $2 ORDER BY seen_at""",
            service,
            since,
        )

    async def start_seconds(self) -> list[float]:
        """Measured time from creating a pod until it was ready, newest 200."""
        rows = await self.pool.fetch(
            """SELECT (p->>'seconds')::float8 AS seconds FROM kavach.scalings s,
                   jsonb_array_elements(s.pods) p
               WHERE s.pods IS NOT NULL ORDER BY s.id DESC LIMIT 200"""
        )
        return [r["seconds"] for r in rows]

    # Models

    async def champion(self, service: str, kind: str) -> Model | None:
        row = await self.pool.fetchrow(
            f"""SELECT {MODEL} FROM kavach.models
                WHERE service = $1 AND kind = $2 AND state = 'champion'""",  # noqa: S608
            service,
            kind,
        )
        if row is None:
            return None
        values = dict(row)
        # A file that changed after training is never loaded.
        if hashlib.sha256(values["file"]).hexdigest() != values.pop("sha256"):
            raise ValueError(f"model {row['id']} does not match its checksum")
        return Model(**values)

    async def champion_id(self, service: str, kind: str) -> int | None:
        return await self.pool.fetchval(
            """SELECT id FROM kavach.models
               WHERE service = $1 AND kind = $2 AND state = 'champion'""",
            service,
            kind,
        )

    async def add_model(self, **values: Any) -> int:
        values["sha256"] = hashlib.sha256(values["file"]).hexdigest()
        names = ", ".join(values)
        marks = ", ".join(f"${i}" for i in range(1, len(values) + 1))
        return await self.pool.fetchval(
            f"INSERT INTO kavach.models ({names}) VALUES ({marks}) RETURNING id",  # noqa: S608
            *values.values(),
        )

    async def promote(self, model: int) -> None:
        """Make one model the champion. The earlier champion is kept for a rollback."""
        async with self.pool.acquire() as conn, conn.transaction():
            row = await conn.fetchrow(
                "SELECT service, kind FROM kavach.models WHERE id = $1 FOR UPDATE", model
            )
            await conn.execute(
                """UPDATE kavach.models SET state = 'retired', changed_at = now()
                   WHERE service = $1 AND kind = $2 AND state = 'champion'""",
                row["service"],
                row["kind"],
            )
            await conn.execute(
                "UPDATE kavach.models SET state = 'champion', changed_at = now() WHERE id = $1",
                model,
            )

    async def roll_back(self, service: str, kind: str, reason: str, actor: str) -> int | None:
        """Withdraw the champion. The newest retired model takes over; without one, Kavach reacts
        to demand only. Returns the model now in use."""
        async with self.pool.acquire() as conn, conn.transaction():
            old = await conn.fetchval(
                """UPDATE kavach.models SET state = 'rolled_back', changed_at = now()
                   WHERE service = $1 AND kind = $2 AND state = 'champion' RETURNING id""",
                service,
                kind,
            )
            new = await conn.fetchval(
                """UPDATE kavach.models SET state = 'champion', changed_at = now() WHERE id =
                       (SELECT id FROM kavach.models WHERE service = $1 AND kind = $2
                          AND state = 'retired' ORDER BY changed_at DESC LIMIT 1) RETURNING id""",
                service,
                kind,
            )
            await conn.execute(
                """INSERT INTO kavach.events (actor, action, service, detail)
                   VALUES ($1, 'model_rolled_back', $2, $3)""",
                actor,
                service,
                {"kind": kind, "withdrawn": old, "now": new, "reason": reason},
            )
            return new

    # Training

    async def training_state(self, service: str) -> asyncpg.Record:
        return await self.pool.fetchrow(
            """SELECT
                 (SELECT max(finished_at) FROM kavach.trainings
                  WHERE service = $1 AND outcome <> 'failed') AS last,
                 (SELECT id FROM kavach.trainings
                  WHERE service = $1 AND finished_at IS NULL) AS open,
                 EXISTS (SELECT FROM kavach.runs WHERE finished_at IS NULL
                         AND purpose <> 'collection') AS measuring""",
            service,
        )

    async def new_windows(self, service: str, since: datetime | None) -> int:
        return await self.pool.fetchval(
            f"""SELECT count(*) FROM kavach.windows w LEFT JOIN kavach.runs r ON r.id = w.run_id
                WHERE w.service = $1 AND {TRAINABLE}
                  AND ($2::timestamptz IS NULL OR w.ended_at > $2)""",  # noqa: S608
            service,
            since,
        )

    async def ask_training(
        self, service: str, trigger: str, actor: str | None = None
    ) -> int | None:
        return await self.pool.fetchval(
            """INSERT INTO kavach.trainings (service, trigger, asked_by) VALUES ($1, $2, $3)
               ON CONFLICT DO NOTHING RETURNING id""",
            service,
            trigger,
            actor,
        )

    async def start_training(self, training: int) -> None:
        await self.pool.execute(
            "UPDATE kavach.trainings SET started_at = now() WHERE id = $1", training
        )

    async def finish_training(self, training: int, outcome: str, detail: dict) -> None:
        await self.pool.execute(
            """UPDATE kavach.trainings SET finished_at = now(), outcome = $2, detail = $3
               WHERE id = $1""",
            training,
            outcome,
            detail,
        )

    async def live_errors(self, service: str) -> list[asyncpg.Record]:
        """The champion's checked forecasts of the last half hour."""
        return await self.pool.fetch(
            """SELECT abs(actual - predicted) AS model, abs(actual - demand) AS simple
               FROM kavach.forecasts f JOIN kavach.models m ON m.id = f.model_id
               WHERE f.service = $1 AND m.state = 'champion' AND actual IS NOT NULL
                 AND made_at > now() - $2::interval ORDER BY made_at""",
            service,
            timedelta(minutes=30),
        )

    async def event(
        self, actor: str, action: str, service: str | None = None, **detail: Any
    ) -> None:
        await self.pool.execute(
            "INSERT INTO kavach.events (actor, action, service, detail) VALUES ($1, $2, $3, $4)",
            actor,
            action,
            service,
            detail,
        )


def as_floats(rows: Sequence[asyncpg.Record], name: str) -> list[float]:
    return [float(r[name]) for r in rows]
