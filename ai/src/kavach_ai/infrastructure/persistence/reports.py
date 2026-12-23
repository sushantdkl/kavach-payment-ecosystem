"""What people may read about Kavach, for the dashboard."""

from datetime import UTC, datetime
from typing import Any

import asyncpg

from ...domain.policies import learning
from .store import TRAINABLE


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
        the worst percentile among them: percentiles cannot be averaged.

        Request figures come only from complete windows. In an incomplete one a pod was not read,
        or its counts cover more than the window, so the chart shows a gap instead of a number
        known to be wrong. `planned` marks scripted demand; a pause is not."""
        step = max(5, minutes * 60 // 360)
        points = await self._all(
            """WITH w AS (
                   SELECT w.*, w.lost = 0 AND w.unread = 0 AS whole,
                          r.family IS DISTINCT FROM 'pause' AND w.run_id IS NOT NULL AS planned
                   FROM kavach.windows w LEFT JOIN kavach.runs r ON r.id = w.run_id
                   WHERE w.service = $1 AND w.ended_at > now() - make_interval(mins => $2))
               SELECT date_bin(make_interval(secs => $3), ended_at, 'epoch') AS at,
                   avg(load) FILTER (WHERE whole)::float8 AS demand,
                   avg(arrivals / seconds) FILTER (WHERE whole)::float8 AS rate,
                   avg(completed / seconds) FILTER (WHERE whole)::float8 AS completed_rate,
                   sum(completed) FILTER (WHERE whole) AS completed,
                   sum(refused) FILTER (WHERE whole) AS refused,
                   sum(failed) FILTER (WHERE whole) AS failed,
                   avg((latency->>'average')::float8) FILTER (WHERE whole)::float8 AS average_ms,
                   max((latency->'percentiles'->>'50')::float8) FILTER (WHERE whole) AS p50_ms,
                   max((latency->'percentiles'->>'95')::float8) FILTER (WHERE whole) AS p95_ms,
                   max((latency->'percentiles'->>'99')::float8) FILTER (WHERE whole) AS p99_ms,
                   min(ready) AS ready, max(wanted) AS wanted, max(starting) AS starting,
                   avg(cpu)::float8 AS cpu, max(throttled)::float8 AS throttled,
                   max(memory)::float8 AS memory, max(db_wait_ms)::float8 AS db_wait_ms,
                   max(anomaly)::float8 AS anomaly, bool_or(unusual) AS unusual,
                   (array_agg(shape ORDER BY ended_at DESC))[1] AS shape, max(run_id) AS run_id,
                   bool_or(planned) AS planned, count(*) FILTER (WHERE NOT whole) AS incomplete
               FROM w GROUP BY 1 ORDER BY 1""",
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
        """Decisions that wanted another number of pods, with what happened. Only an applied
        decision has an outcome: before 22 December a change by the HPA was linked to the SHADOW
        decision just before it."""
        return await self._all(
            """SELECT d.*, s.settled_at, s.outcome, s.pods
               FROM kavach.decisions d
               LEFT JOIN kavach.scalings s ON s.decision_id = d.id AND d.result = 'applied'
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

    async def training_status(self, service: str) -> dict:
        """What the trainer will do next and why, by the rule it uses itself (bootstrap/trainer.py).

        Read from the database only: if the trainer is down, this says what it would do.
        """
        row = await self.pool.fetchrow(
            f"""WITH last AS (
                   SELECT max(finished_at) AS at FROM kavach.trainings
                   WHERE service = $1 AND outcome <> 'failed')
               SELECT last.at AS last, live.checked, live.error AS live,
                 (SELECT to_jsonb(t) FROM (SELECT id, trigger, asked_by, asked_at, started_at
                      FROM kavach.trainings WHERE service = $1 AND finished_at IS NULL) t) AS open,
                 (SELECT to_jsonb(r) FROM (SELECT name, purpose, family, started_at
                      FROM kavach.runs WHERE finished_at IS NULL AND purpose <> 'collection'
                      ORDER BY started_at DESC LIMIT 1) r) AS held_by,
                 (SELECT to_jsonb(r) FROM (SELECT name, family, started_at
                      FROM kavach.runs WHERE finished_at IS NULL AND purpose = 'collection'
                      ORDER BY started_at DESC LIMIT 1) r) AS collecting,
                 (SELECT count(*) FROM kavach.windows w LEFT JOIN kavach.runs r ON r.id = w.run_id
                  WHERE w.service = $1 AND {TRAINABLE}
                    AND (last.at IS NULL OR w.ended_at > last.at)) AS new,
                 (SELECT (settings->>'promised_mae')::float8 FROM kavach.models
                  WHERE service = $1 AND kind = 'forecast' AND state = 'champion') AS promised
               FROM last CROSS JOIN LATERAL (
                   SELECT count(*) AS checked, avg(abs(f.actual - f.predicted))::float8 AS error
                   FROM kavach.forecasts f JOIN kavach.models m ON m.id = f.model_id
                   WHERE f.service = $1 AND m.state = 'champion' AND f.actual IS NOT NULL
                     AND f.made_at > now() - interval '30 minutes') live""",  # noqa: S608
            service,
        )
        hours = None
        if row["last"]:
            hours = (datetime.now(UTC) - row["last"]).total_seconds() / 3600
        live = row["live"] if row["checked"] >= learning.CHECKED else None
        due = learning.reason_to_train(row["new"], hours, live, row["promised"])
        found = row["open"]
        if found and found["started_at"]:
            state = "training"
        elif row["held_by"]:
            state = "waiting_for_measurement"  # the trainer does nothing while anything is measured
        elif found:
            state = "asked"
        elif due:
            state = "due"
        elif row["new"] < learning.FEWEST:
            state = "not_enough_data"
        else:
            state = "up_to_date"
        return {
            "state": state,
            "next": due,
            "held_by": row["held_by"],
            "collecting": row["collecting"],
            "open": found,
            "last": row["last"],
            "hours_since": hours,
            "new_windows": row["new"],
            "live_error": live,
            "promised_error": row["promised"],
            "rule": {
                "fewest": learning.FEWEST,
                "enough_new": learning.ENOUGH_NEW,
                "every_hours": learning.EVERY_HOURS,
                "degraded": learning.DEGRADED,
                "checked": learning.CHECKED,
            },
        }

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
