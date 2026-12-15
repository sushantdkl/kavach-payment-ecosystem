"""What people may read about Kavach, for the dashboard."""

from typing import Any

import asyncpg


class Reports:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self.pool = pool

    async def _all(self, query: str, *values: Any) -> list[dict]:
        return [dict(r) for r in await self.pool.fetch(query, *values)]

    async def services(self) -> list[dict]:
        return await self._all(
            """SELECT s.name, s.mode, s.headroom, s.anomaly_guard, s.smallest, s.largest,
                   s.objective_ms,
                   CASE WHEN manual_until > now() THEN manual END AS manual,
                   CASE WHEN manual_until > now() THEN manual_until END AS manual_until,
                   c.per_pod AS capacity, c.measured_at AS capacity_measured_at, c.detail AS
                       capacity_detail,
                   to_jsonb(w) - 'service' - 'run_id' AS latest,
                   (SELECT to_jsonb(d) - 'service' FROM kavach.decisions d
                    WHERE d.service = s.name ORDER BY at DESC LIMIT 1) AS decision,
                   (SELECT count(*) FROM kavach.windows x WHERE x.service = s.name) AS windows
               FROM kavach.services s
               LEFT JOIN LATERAL (SELECT * FROM kavach.capacities
                   WHERE service = s.name ORDER BY id DESC LIMIT 1) c ON true
               LEFT JOIN LATERAL (SELECT * FROM kavach.windows
                   WHERE service = s.name ORDER BY ended_at DESC LIMIT 1) w ON true
               ORDER BY s.name"""
        )

    async def telemetry(self, service: str, minutes: int) -> dict:
        """At most about 360 points. A point that joins several windows shows the mean demand and
        the worst percentile among them: percentiles cannot be averaged."""
        step = max(5, minutes * 60 // 360)
        points = await self._all(
            """SELECT date_bin(make_interval(secs => $3), ended_at, 'epoch') AS at,
                   avg(load)::float8 AS demand, avg(arrivals / seconds)::float8 AS rate,
                   sum(completed) AS completed, sum(refused) AS refused, sum(failed) AS failed,
                   avg((latency->>'average')::float8)::float8 AS average_ms,
                   max((latency->'percentiles'->>'50')::float8) AS p50_ms,
                   max((latency->'percentiles'->>'95')::float8) AS p95_ms,
                   max((latency->'percentiles'->>'99')::float8) AS p99_ms,
                   min(ready) AS ready, max(wanted) AS wanted, max(starting) AS starting,
                   avg(cpu)::float8 AS cpu, max(throttled)::float8 AS throttled,
                   max(memory)::float8 AS memory, max(db_wait_ms)::float8 AS db_wait_ms,
                   max(anomaly)::float8 AS anomaly, bool_or(unusual) AS unusual,
                   (array_agg(shape ORDER BY ended_at DESC))[1] AS shape, max(run_id) AS run_id
               FROM kavach.windows
               WHERE service = $1 AND ended_at > now() - make_interval(mins => $2)
               GROUP BY 1 ORDER BY 1""",
            service,
            minutes,
            float(step),
        )
        return {"step_seconds": step, "points": points}

    async def forecasts(self, service: str, minutes: int) -> list[dict]:
        step = max(5, minutes * 60 // 360)
        return await self._all(
            """SELECT date_bin(make_interval(secs => $3), due_at, 'epoch') AS at,
                   avg(predicted)::float8 AS predicted, avg(actual)::float8 AS actual,
                   max(model_id) AS model_id
               FROM kavach.forecasts
               WHERE service = $1 AND due_at > now() - make_interval(mins => $2)
               GROUP BY 1 ORDER BY 1""",
            service,
            minutes,
            float(step),
        )

    async def accuracy(self, service: str) -> dict | None:
        row = await self.pool.fetchrow(
            """SELECT count(*) AS checked, avg(abs(actual - predicted))::float8 AS mae,
                   sqrt(avg((actual - predicted) ^ 2))::float8 AS rmse,
                   avg(abs(actual - demand))::float8 AS last_value_mae
               FROM kavach.forecasts f JOIN kavach.models m ON m.id = f.model_id
               WHERE f.service = $1 AND m.state = 'champion' AND actual IS NOT NULL
                 AND made_at > now() - interval '1 hour'""",
            service,
        )
        return dict(row) if row["checked"] else None

    async def decisions(self, service: str, before: int | None, limit: int) -> list[dict]:
        return await self._all(
            """SELECT * FROM kavach.decisions WHERE service = $1 AND ($2::bigint IS NULL OR id < $2)
               ORDER BY id DESC LIMIT $3""",
            service,
            before,
            limit,
        )

    async def changes(self, service: str, limit: int) -> list[dict]:
        """Decisions that wanted another number of pods, with what happened."""
        return await self._all(
            """SELECT d.*, s.settled_at, s.outcome, s.pods
               FROM kavach.decisions d LEFT JOIN kavach.scalings s ON s.decision_id = d.id
               WHERE d.service = $1 AND d.replicas <> d.wanted ORDER BY d.id DESC LIMIT $2""",
            service,
            limit,
        )

    async def scalings(self, service: str, limit: int) -> list[dict]:
        return await self._all(
            "SELECT * FROM kavach.scalings WHERE service = $1 ORDER BY id DESC LIMIT $2",
            service,
            limit,
        )

    async def models(self, service: str, limit: int) -> list[dict]:
        return await self._all(
            """SELECT id, service, kind, algorithm, schema_version, horizon, state, trained_from,
                   trained_to, windows, metrics, settings, sha256, created_at, changed_at,
                   length(file) AS bytes
               FROM kavach.models WHERE service = $1 ORDER BY id DESC LIMIT $2""",
            service,
            limit,
        )

    async def trainings(self, service: str, limit: int) -> list[dict]:
        return await self._all(
            "SELECT * FROM kavach.trainings WHERE service = $1 ORDER BY id DESC LIMIT $2",
            service,
            limit,
        )

    async def runs(self, purpose: str | None, limit: int) -> list[dict]:
        return await self._all(
            """SELECT * FROM kavach.runs
               WHERE family <> 'pause' AND ($1::text IS NULL OR purpose = $1)
               ORDER BY id DESC LIMIT $2""",
            purpose,
            limit,
        )

    async def events(self, limit: int) -> list[dict]:
        return await self._all("SELECT * FROM kavach.events ORDER BY id DESC LIMIT $1", limit)

    async def change_service(self, actor: str, service: str, changes: dict[str, Any]) -> bool:
        """`changes` uses checked field names only, see presentation/api.py."""
        names = list(changes)
        assignments = ", ".join(f"{name} = ${i}" for i, name in enumerate(names, start=2))
        async with self.pool.acquire() as conn, conn.transaction():
            done = await conn.execute(
                f"UPDATE kavach.services SET {assignments} WHERE name = $1",  # noqa: S608
                service,
                *changes.values(),
            )
            if done != "UPDATE 1":
                return False
            shown = {k: v.isoformat() if hasattr(v, "isoformat") else v for k, v in changes.items()}
            await conn.execute(
                """INSERT INTO kavach.events (actor, action, service, detail)
                   VALUES ($1, 'settings_changed', $2, $3)""",
                actor,
                service,
                shown,
            )
            return True
