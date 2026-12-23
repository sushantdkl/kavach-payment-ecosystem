"""The control loop of one service: measure, judge, forecast, decide, act, and check the outcome."""

import logging
from collections import deque
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from typing import Any

from ...domain import features, unusual
from ...domain.entities import Mode, Window
from ...domain.policies import baseline, burst, headroom, learning
from ...domain.policies.decision import Action, Decision, Limits, Situation, decide, turns
from ..ports import Cluster, Forecaster, Model, Settings, Telemetry, Workload
from .observe import join

log = logging.getLogger("kavach_ai.control")

STEP = timedelta(seconds=features.STEP_SECONDS)
HISTORY = 180  # windows: 15 minutes
FEWEST_REQUESTS = 20  # one of them can lie beyond the 95th percentile
DB_WAIT_MS = 20.0
GIVE_UP = timedelta(seconds=120)  # for pods to become ready
DISTRUST_LIMIT = 60  # windows of bad forecasts before the model is withdrawn


@dataclass
class Promise:
    """A forecast that waits to be compared with what really happened."""

    made_at: datetime
    due_at: datetime
    model: int
    demand: float
    predicted: float
    planned: float  # with the headroom of that moment


@dataclass
class Change:
    """Pods that were asked for and are being watched."""

    id: int
    seen_at: datetime
    known: set[str]
    after: int


@dataclass
class Budget:
    """Processor cores that all scaled services together may reserve."""

    cores: float
    used: dict[str, float] = field(default_factory=dict)

    def room_for(self, service: str, per_pod: float) -> int:
        others = sum(cores for name, cores in self.used.items() if name != service)
        return int((self.cores - others) / per_pod + 1e-9)


class Controller:
    def __init__(
        self,
        service: str,
        store: Any,
        cluster: Cluster,
        telemetry: Telemetry,
        load_model: Any,
        budget: Budget,
    ) -> None:
        self.service, self.store = service, store
        self.cluster, self.telemetry = cluster, telemetry
        self.load_model, self.budget = load_model, budget
        self.history: deque[Window] = deque(maxlen=HISTORY)
        self.normal = baseline.Baseline()
        self.adaptive = headroom.Adaptive()
        self.shortfalls: deque[float] = deque(maxlen=240)  # 20 minutes
        self.model_errors: deque[float] = deque(maxlen=240)
        self.simple_errors: deque[float] = deque(maxlen=240)
        self.promises: deque[Promise] = deque()
        self.needs: deque[int] = deque(maxlen=2 * Limits.wait_down)
        self.model: Model | None = None
        self.predictor: Forecaster | None = None
        self.detector: tuple[Model, Any] | None = None
        self.since_change = 1_000
        self.distrusted = 0
        self.wanted: int | None = None
        self.change: Change | None = None
        self.applied: tuple[int, int] | None = None  # the last decision carried out: id, pods
        self.read_at: datetime | None = None  # the last successful reading
        self.read_clock = 0.0
        self.status: dict[str, float] = {}

    async def start(self) -> None:
        """Remember what was learned before a restart."""
        self.history.extend(await self.store.recent_windows(self.service, HISTORY))
        for window in self.history:
            self.normal = baseline.learn(self.normal, window.load)
        await self._load_models()
        if self.model:
            for row in await self.store.checked_forecasts(self.model.id, 240):
                self._learn_from(row["demand"], row["predicted"], row["actual"])

    async def _load_models(self) -> None:
        current = await self.store.champion_id(self.service, "forecast")
        if current != (self.model.id if self.model else None):
            self.model = await self.store.champion(self.service, "forecast") if current else None
            if self.model and self.model.schema_version != features.SCHEMA:
                log.warning("model uses another feature schema", extra={"fields": {"id": current}})
                self.model = None
            m = self.model
            self.predictor = self.load_model(m.algorithm, m.file) if m else None
            for errors in (self.shortfalls, self.model_errors, self.simple_errors, self.promises):
                errors.clear()
            self.adaptive, self.distrusted = headroom.Adaptive(), 0
        current = await self.store.champion_id(self.service, "anomaly")
        if current != (self.detector[0].id if self.detector else None):
            found = await self.store.champion(self.service, "anomaly") if current else None
            self.detector = (found, self._scorer(found)) if found else None

    def _scorer(self, model: Model) -> Any:
        if model.algorithm == "robust_distance":
            simple = unusual.RobustDistance(model.settings["centres"], model.settings["spreads"])
            return simple.score
        forest = self.load_model(model.algorithm, model.file)
        return lambda row: forest.predict_many([row])[0]

    async def tick(self, now: datetime, clock: float) -> Decision | None:
        """One round. `clock` is a monotonic time in seconds.

        The first round after a start only notes where the counters stand."""
        settings = await self.store.settings(self.service)
        workload = await self.cluster.workload(self.service)
        readings, unread = await self.telemetry.read(self.service, workload.pods)
        # Measured between readings, not between rounds, because a round can fail half-way.
        first, seconds = self.read_at is None, max(clock - self.read_clock, 0.001)
        self.read_at, self.read_clock = now, clock
        resources = await self.telemetry.resources(self.service)
        self.budget.used[self.service] = workload.wanted * workload.cpu_limit
        await self._watch_pods(now, workload)
        if first:
            return None
        window = join(
            self.service, now, seconds, workload, readings, unread, resources, settings.weights
        )
        if self.history and now - self.history[-1].ended_at > 1.5 * STEP:
            self.history.clear()  # a gap would make "one minute ago" wrong
        self.history.append(window)

        score, is_unusual = self._judge()
        self.normal = baseline.learn(self.normal, window.load, is_unusual)
        shape = burst.read([w.load for w in self.history], self.normal)
        await self.store.add_window(window, shape.shape, score, is_unusual, settings.run_id)

        await self._check_promises(window)
        await self._load_models()
        if settings.mode == Mode.OFF or settings.capacity is None:
            self.status = {"demand": window.load, "wanted": workload.wanted}
            return None

        predicted = self._predict()
        trusted = learning.still_trusted(list(self.model_errors), list(self.simple_errors))
        keep = settings.headroom
        if keep is None:
            keep = self.adaptive.headroom(list(self.shortfalls))
        if predicted is not None and self.model:
            due = now + self.model.horizon * STEP
            self.promises.append(
                Promise(now, due, self.model.id, window.load, predicted, predicted / (1 - keep))
            )
            await self.store.add_forecast(
                self.service, now, due, self.model.id, window.load, predicted
            )
            await self._withdraw_if_bad(trusted)

        situation = await self._situation(
            now, settings, workload, window, predicted if trusted else None, keep, is_unusual
        )
        limits = Limits(smallest=settings.smallest, largest=settings.largest)
        decision = decide(situation, limits)
        self.needs.append(decision.need)
        await self._act(now, settings, workload, window, situation, decision, predicted, shape)
        return decision

    async def stale(self, now: datetime) -> None:
        """Measuring failed. Nothing is changed while Kavach cannot see."""
        if self.read_at is None or self.wanted is None:
            return
        settings = await self.store.settings(self.service)
        age = (now - self.read_at).total_seconds()
        if settings.mode == Mode.OFF or settings.capacity is None or age < Limits.oldest_seconds:
            return
        situation = Situation(
            demand=0,
            forecast=None,
            capacity=settings.capacity,
            headroom=settings.headroom or headroom.START,
            wanted=self.wanted,
            ready=0,
            age_seconds=age,
        )
        d = decide(situation, Limits())
        await self._record(now, settings, situation, d, None, {}, "not_applied")

    def _judge(self) -> tuple[float | None, bool]:
        if not self.detector:
            return None, False
        model, scorer = self.detector
        row = unusual.build(list(self.history), model.settings["usual_mix"])
        if row is None:
            return None, False
        score = float(scorer(row))
        return score, score > model.settings["threshold"]

    def _predict(self) -> float | None:
        if not self.model or not self.predictor:
            return None
        row = features.build(list(self.history))
        if row is None:
            return None
        return features.forecast(list(self.history), self.predictor.predict_many([row])[0])

    def _learn_from(self, demand: float, predicted: float, actual: float) -> None:
        self.shortfalls.append(headroom.shortfall(actual, predicted))
        self.model_errors.append(abs(actual - predicted))
        self.simple_errors.append(abs(actual - demand))

    async def _check_promises(self, window: Window) -> None:
        while self.promises and self.promises[0].due_at <= window.ended_at + STEP / 2:
            promise = self.promises.popleft()
            if window.ended_at - promise.due_at > STEP / 2 or window.unread:
                continue  # that moment was not measured
            self._learn_from(promise.demand, promise.predicted, window.load)
            self.adaptive = self.adaptive.after(missed=window.load > promise.planned)
            await self.store.set_actual(self.service, promise.made_at, promise.model, window.load)

    async def _withdraw_if_bad(self, trusted: bool) -> None:
        self.distrusted = 0 if trusted else self.distrusted + 1
        if self.distrusted >= DISTRUST_LIMIT:
            new = await self.store.roll_back(
                self.service, "forecast", "worse_than_last_value", "kavach"
            )
            log.warning("model withdrawn", extra={"fields": {"service": self.service, "now": new}})

    async def _situation(
        self,
        now: datetime,
        settings: Settings,
        workload: Workload,
        window: Window,
        forecast: float | None,
        keep: float,
        is_unusual: bool,
    ) -> Situation:
        assert settings.capacity  # noqa: S101 - checked by the caller
        self.since_change += 1
        cpu = None
        if window.cpu is not None and window.ready:
            cpu = window.cpu / (window.ready * workload.cpu_limit)
        waiting = max((now - p.created_at for p in workload.starting), default=timedelta())
        changes = await self.store.recent_changes(self.service, now - timedelta(minutes=5))
        return Situation(
            demand=window.load,
            forecast=forecast,
            capacity=settings.capacity,
            headroom=keep,
            wanted=workload.wanted,
            ready=window.ready,
            complete=window.complete,
            room_for=self.budget.room_for(self.service, workload.cpu_limit),
            unusual=is_unusual and settings.anomaly_guard,
            slow=self._slow(settings.objective_ms),
            cpu_share=cpu,
            db_waiting=(window.db_wait_ms or 0) > DB_WAIT_MS,
            starting_seconds=waiting.total_seconds(),
            since_change=self.since_change,
            recent_needs=list(self.needs),
            turns=turns([c["change"] for c in changes]),
            manual=settings.manual,
        )

    def _slow(self, objective: float) -> bool:
        """The objective was missed in two windows in a row, each with enough requests."""
        last = [w.latency for w in list(self.history)[-2:]]
        return len(last) == 2 and all(
            x is not None and x.count >= FEWEST_REQUESTS and x.percentiles[95] > objective
            for x in last
        )

    async def _act(
        self,
        now: datetime,
        settings: Settings,
        workload: Workload,
        window: Window,
        situation: Situation,
        decision: Decision,
        predicted: float | None,
        shape: burst.Reading,
    ) -> None:
        result = "not_needed"
        extra: tuple[str, ...] = ()
        if decision.replicas != workload.wanted:
            result = "not_applied"
            if settings.mode == Mode.ACTIVE:
                if self.service in await self.cluster.other_scalers():
                    extra = ("another_autoscaler_is_in_charge",)
                else:
                    try:
                        await self.cluster.scale(self.service, decision.replicas)
                        result = "applied"
                    except Exception as exc:
                        log.exception("scaling failed")
                        result, extra = "failed", (type(exc).__name__,)
        shown = Decision(
            decision.action, decision.replicas, decision.need, (*decision.reasons, *extra)
        )
        inputs = {
            "shape": shape.shape,
            "baseline": self.normal.mean if self.normal.seen >= baseline.SETTLED else None,
            "horizon_seconds": self.model.horizon * features.STEP_SECONDS if self.model else None,
            "predicted": predicted,
            "p95_ms": window.latency.percentiles[95] if window.latency else None,
        }
        recorded = await self._record(now, settings, situation, shown, predicted, inputs, result)
        if result == "applied":
            self.applied = (recorded, decision.replicas)
        self.status = {
            "demand": window.load,
            "wanted": workload.wanted,
            "need": decision.need,
            "headroom": situation.headroom,
            **({"forecast": predicted} if predicted is not None else {}),
        }

    async def _record(
        self,
        now: datetime,
        settings: Settings,
        s: Situation,
        d: Decision,
        predicted: float | None,
        inputs: dict[str, Any],
        result: str,
    ) -> int:
        kept = asdict(s)
        for shown_elsewhere in ("demand", "forecast", "capacity", "headroom", "wanted"):
            del kept[shown_elsewhere]
        return await self.store.add_decision(
            service=self.service,
            at=now,
            mode=settings.mode,
            action=Action(d.action).value,
            wanted=s.wanted,
            replicas=d.replicas,
            need=d.need,
            demand=s.demand,
            forecast=s.forecast,
            headroom=s.headroom,
            capacity=s.capacity,
            model_id=self.model.id if self.model and predicted is not None else None,
            reasons=list(d.reasons),
            inputs={**kept, **inputs},
            result=result,
        )

    async def _watch_pods(self, now: datetime, workload: Workload) -> None:
        """Follow every change of the pod count, whoever made it, until the pods really exist."""
        if self.wanted is not None and workload.wanted != self.wanted:
            if self.change:
                await self._finish(now, workload, "superseded")
            known = {p.name for p in workload.pods if p.created_at < now - 1.5 * STEP}
            # Only a change Kavach made names its decision. One made by the HPA or a person does
            # not, even if a SHADOW decision had asked for the same.
            ours = self.applied[0] if self.applied and self.applied[1] == workload.wanted else None
            self.applied = None
            id_ = await self.store.add_scaling(
                self.service, ours, now, self.wanted, workload.wanted
            )
            self.change, self.since_change = Change(id_, now, known, workload.wanted), 0
        self.wanted = workload.wanted
        if self.change:
            staying = [p for p in workload.pods if not p.leaving]
            if len(workload.ready) == len(staying) == workload.wanted:
                await self._finish(now, workload, "settled")
            elif now - self.change.seen_at > GIVE_UP:
                await self._finish(now, workload, "timed_out")

    async def _finish(self, now: datetime, workload: Workload, outcome: str) -> None:
        assert self.change  # noqa: S101 - checked by the caller
        pods = [
            {"name": p.name, "seconds": (p.ready_at - p.created_at).total_seconds()}
            for p in workload.ready
            if p.ready_at and p.name not in self.change.known
        ]
        await self.store.finish_scaling(self.change.id, now, outcome, pods)
        self.change = None
