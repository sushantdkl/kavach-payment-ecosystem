"""ai-trainer: checks every minute whether a model should be trained, and trains it."""

import asyncio
import logging
from datetime import UTC, datetime

from ..application.use_cases import train
from ..domain.policies import learning
from ..domain.statistics.descriptive import mean
from ..infrastructure.forecasting.learners import Learners
from ..infrastructure.health import Heartbeat, serve
from ..infrastructure.persistence.store import Store, as_floats, connect
from .config import Settings

log = logging.getLogger("kavach_ai.trainer")
JOBS = {"forecast": train.train_forecast, "anomaly": train.train_detector}


async def run(settings: Settings) -> None:
    pool = await connect(settings.database_url.get_secret_value(), "ai-trainer", size=2)
    store, learners, heart = Store(pool), Learners(settings.threads), Heartbeat(3600)
    for name in settings.names:
        await store.add_service(name)
    serve(9000, heart, dict)
    while True:
        for name in settings.names:
            try:
                await check(store, learners, name, settings.horizon)
            except Exception:
                log.exception("check failed", extra={"fields": {"service": name}})
        heart.beat()
        await asyncio.sleep(settings.check_seconds)


async def check(store: Store, learners: Learners, service: str, horizon: int) -> None:
    state = await store.training_state(service)
    if state["measuring"]:
        return  # training uses processor time and would disturb the measurement
    training = state["open"]
    if training is None:
        champion = await store.champion(service, "forecast")
        live = as_floats(await store.live_errors(service), "model")
        hours = None
        if state["last"]:
            hours = (datetime.now(UTC) - state["last"]).total_seconds() / 3600
        trigger = learning.reason_to_train(
            await store.new_windows(service, state["last"]),
            hours,
            mean(live) if len(live) >= learning.CHECKED else None,
            champion.settings["promised_mae"] if champion else None,
        )
        if trigger is None:
            return
        training = await store.ask_training(service, trigger)
        if training is None:
            return  # an operator asked at the same moment
    await store.start_training(training)
    log.info("training", extra={"fields": {"service": service, "id": training}})
    detail, outcomes = {}, []
    for kind, job in JOBS.items():
        options = (horizon,) if kind == "forecast" else ()
        try:
            found = await job(store, learners, service, *options)
            outcomes.append("promoted" if found["promoted"] else "kept")
        except train.NotEnough as exc:
            found = {"not_enough": str(exc)}
            outcomes.append("not_enough_data")
        except Exception as exc:
            log.exception("training failed")
            found = {"error": repr(exc)}
            outcomes.append("failed")
        detail[kind] = train.finite(found)
    await store.finish_training(training, outcomes[0], detail)
    log.info("trained", extra={"fields": {"service": service, "outcomes": outcomes}})
