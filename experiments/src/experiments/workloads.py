"""Planned request rates. A plan says when scripted customers *send* requests. Everything that is
measured afterwards (arrivals, latency, processor time, pods) comes from the running system.

A rate is written as a multiple of a normal level, so the same plan fits both services.
"""

import math
import random
from dataclasses import dataclass, field

FAMILIES = (
    "steady",
    "day",
    "ramp",
    "spike",
    "flash_crowd",
    "recurring",
    "oscillating",
    "attack_credentials",
    "attack_probing",
)


@dataclass(frozen=True)
class Plan:
    family: str
    seed: int
    seconds: int
    levels: list[float]  # one multiple of the normal rate per second
    abnormal: list[list[int]] = field(default_factory=list)  # [start, end] of attack-like parts
    abnormal_levels: list[float] = field(default_factory=list)  # extra attack-like requests
    details: dict = field(default_factory=dict)


def make(family: str, seed: int, seconds: int = 600) -> Plan:
    """The same family, seed and length always give the same plan."""
    r = random.Random(f"{family}-{seed}")
    levels = [1.0] * seconds
    extra = [0.0] * seconds
    abnormal: list[list[int]] = []
    details: dict = {}

    if family == "steady":
        level = r.uniform(0.6, 2.0)
        levels = [level] * seconds
        details = {"level": level}
    elif family == "day":
        # Two busy periods, as in a day pressed into one run.
        low, high = r.uniform(0.3, 0.7), r.uniform(1.8, 3.2)
        first, second = r.uniform(0.25, 0.35), r.uniform(0.65, 0.78)
        for t in range(seconds):
            x = t / seconds
            hump = math.exp(-(((x - first) / 0.09) ** 2)) + 0.8 * math.exp(
                -(((x - second) / 0.1) ** 2)
            )
            levels[t] = low + (high - low) * hump
        details = {"low": low, "high": high}
    elif family == "ramp":
        top, rise = r.uniform(2.5, 5.0), r.uniform(0.25, 0.5)
        hold = r.uniform(0.1, 0.25)
        start = 0.08
        for t in range(seconds):
            x = t / seconds
            if x < start:
                share = 0.0
            elif x < start + rise:
                share = (x - start) / rise
            elif x < start + rise + hold:
                share = 1.0
            else:
                share = max(1 - (x - start - rise - hold) / 0.15, 0.0)
            levels[t] = 1 + (top - 1) * share
        details = {"top": top, "rise_seconds": rise * seconds}
    elif family == "spike":
        count = r.randint(2, 3)
        details = {"spikes": []}
        for n in range(count):
            at = int(seconds * (n + r.uniform(0.25, 0.65)) / count)
            length, top = r.randint(15, 40), r.uniform(3.0, 5.5)
            for t in range(at, min(at + length, seconds)):
                levels[t] = top
            details["spikes"].append({"at": at, "seconds": length, "top": top})
    elif family == "flash_crowd":
        at, onset = int(seconds * r.uniform(0.2, 0.35)), r.randint(8, 30)
        hold, top = int(seconds * r.uniform(0.2, 0.35)), r.uniform(3.5, 6.0)
        fade = r.uniform(30, 70)
        for t in range(at, seconds):
            since = t - at
            if since < onset:
                share = since / onset
            elif since < onset + hold:
                share = 1.0
            else:
                share = math.exp(-(since - onset - hold) / fade)
            levels[t] = 1 + (top - 1) * share
        details = {"at": at, "onset": onset, "hold": hold, "top": top}
    elif family == "recurring":
        period, length, top = r.randint(60, 120), r.randint(12, 25), r.uniform(2.5, 4.5)
        for t in range(seconds):
            if t % period >= period - length:
                levels[t] = top
        details = {"period": period, "seconds": length, "top": top}
    elif family == "oscillating":
        period, middle, swing = r.uniform(30, 90), r.uniform(1.3, 2.2), r.uniform(0.35, 0.7)
        levels = [middle * (1 + swing * math.sin(2 * math.pi * t / period)) for t in range(seconds)]
        details = {"period": period, "middle": middle, "swing": swing}
    elif family in ("attack_credentials", "attack_probing"):
        level = r.uniform(0.8, 1.5)
        levels = [level] * seconds
        at, length = int(seconds * r.uniform(0.3, 0.45)), int(seconds * r.uniform(0.2, 0.35))
        strength = r.uniform(1.5, 4.0)
        for t in range(at, at + length):
            extra[t] = strength
        abnormal = [[at, at + length]]
        details = {"level": level, "strength": strength}
    else:
        raise ValueError(f"unknown family: {family}")
    return Plan(family, seed, seconds, levels, abnormal, extra, details)


def arrivals(rates: list[float], r: random.Random) -> list[float]:
    """Moments at which independent customers act: a Poisson process whose rate changes each second.

    In every second the count is Poisson(rate) and the moments are spread evenly at random.
    """
    moments: list[float] = []
    for second, rate in enumerate(rates):
        at = second + (r.expovariate(rate) if rate > 0 else 1.0)
        while at < second + 1:
            moments.append(at)
            at += r.expovariate(rate)
    return moments
