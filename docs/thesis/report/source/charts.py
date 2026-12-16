"""Charts of the thesis. Every number is read from a recorded file or is a published result of the first study."""
import csv
import json
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).parent
DATA, OUT, ROOT = HERE / "data", HERE.parent / "figures", HERE.parents[3]
BLUE, ORANGE, GREEN, INK, MUTED = "#3B67B5", "#D9730D", "#1B9E77", "#1f2937", "#6b7280"
plt.rcParams.update({"font.family": "Segoe UI", "font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
                     "axes.edgecolor": "#9ca3af", "axes.grid": True, "axes.grid.axis": "y", "grid.color": "#e5e7eb", "axes.axisbelow": True, "axes.titleweight": "bold",
                     "axes.titlesize": 11.5, "axes.titlelocation": "left", "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED, "ytick.left": False, "legend.frameon": False})


def save(name):
    plt.tight_layout()
    plt.savefig(OUT / f"{name}.png", dpi=220)
    plt.close()


runs = [r for r in csv.DictReader((DATA / "first-study-runs.csv").open(encoding="utf-8")) if r["status"] == "PASS"]
NAMES = {"steady": "steady", "ramp": "ramp", "flash": "flash\ncrowd", "repeated_burst": "repeated\nbursts", "oscillatory": "oscillating", "sustained_overload": "sustained\noverload", "hybrid": "hybrid", "recovery": "recovery"}
STRATEGIES = [("STATIC", "Four static pods", GREEN, "s"), ("HPA_TUNED", "Tuned HPA", ORANGE, "o"), ("KAVACH", "Kavach (first study)", BLUE, "^")]


def first_study(field, name, title, log=False):
    plt.figure(figsize=(8.6, 4.1))
    for k, (code, label, colour, marker) in enumerate(STRATEGIES):
        for i, s in enumerate(NAMES):
            v = [float(r[field]) for r in runs if r["scenario"] == s and r["strategy"] == code]
            x = i + (k - 1) * .25
            plt.plot([x] * len(v), v, marker, color=colour, ms=5, alpha=.55, mec="white", mew=.5)
            plt.plot([x - .1, x + .1], [statistics.median(v)] * 2, color=colour, lw=2.6, label=label if i == 0 else None)
    plt.xticks(range(len(NAMES)), NAMES.values())
    if log:
        plt.yscale("log")
        plt.yticks([10, 100, 1000, 10000], ["10", "100", "1,000", "10,000"])
        plt.axhline(300, color=MUTED, ls="--", lw=1)
        plt.text(-.45, 335, "objective 300 ms", color=MUTED, fontsize=9.5)
    plt.title(title, pad=30)
    plt.legend(ncol=3, loc="lower left", bbox_to_anchor=(-.02, 1.0), fontsize=10)
    save(name)


first_study("p95_latency_ms", "old_p95", "P95 latency per run in ms (logarithmic scale); bars show the median of five runs", log=True)
first_study("pod_seconds", "old_pods", "Pod-seconds per run; bars show the median of five runs")

fig, (a, b) = plt.subplots(1, 2, figsize=(8.6, 3.5))
v = [55.3, 42.2, 33.4, 7.3]
a.bar(["5 s", "10 s", "15 s", "30 s"], v, color=BLUE, width=.55)
a.set_title("Better than last value by horizon (%),\nsimulated measurements")
for i, y in enumerate(v):
    a.text(i, y + 1, f"{y}", ha="center", color=INK)
labels, v = ["learnt from simulation,\nfirst check", "learnt from simulation,\nlater check", "refitted, best", "refitted, worst"], [33.6, 20.7, 1.0, -6.9]
b.barh(labels[::-1], v[::-1], color=[ORANGE, ORANGE, BLUE, BLUE], height=.55)
b.grid(axis="x"); b.grid(axis="y", visible=False); b.axvline(0, color="#9ca3af", lw=1)
b.set_xlim(-14, 42)
b.set_title("Better than last value (%),\nreal measurements, 10 s ahead")
for i, y in enumerate(v[::-1]):
    b.text(y + (1 if y > 0 else -1), i, f"{y}", va="center", ha="left" if y > 0 else "right", color=INK)
save("old_skill")

plt.figure(figsize=(8.6, 3.3))
changes = [("Trust every forecast", -44, 15), ("No pause between steps", -28, 4), ("Ignore every forecast", 22, -4), ("No headroom", 23, -8)]
y = range(len(changes))
plt.barh([i + .19 for i in y], [c[1] for c in changes], height=.34, color=BLUE, label="missing capacity")
plt.barh([i - .19 for i in y], [c[2] for c in changes], height=.34, color=ORANGE, label="pod-seconds")
for i, (_, d, p) in enumerate(changes):
    plt.text(d + (1 if d > 0 else -1), i + .19, f"{d:+d}%", va="center", ha="left" if d > 0 else "right", color=INK, fontsize=10)
    plt.text(p + (1 if p > 0 else -1), i - .19, f"{p:+d}%", va="center", ha="left" if p > 0 else "right", color=INK, fontsize=10)
plt.yticks(list(y), [c[0] for c in changes]); plt.axvline(0, color="#9ca3af", lw=1); plt.xlim(-54, 38)
plt.grid(axis="x"); plt.grid(axis="y", visible=False)
plt.title("Change against the deployed settings, replay of recorded decisions", pad=26)
plt.legend(ncol=2, loc="lower left", bbox_to_anchor=(-.02, 1.0), fontsize=10)
save("old_sensitivity")

costs = [("Sign in", 74.44, 0), ("Check a session", 7.89, 0), ("Renew a session", 9.68, 0), ("Sign out", 10.87, 0), ("Read the wallet", 9.31, 1), ("Read the history", 10.27, 1),
         ("Send money", 16.35, 1), ("Ask for a payment", 15.45, 1), ("Look at a payment", 9.51, 1), ("Pay", 18.85, 1)]
plt.figure(figsize=(8.6, 3.9))
plt.barh([c[0] for c in costs][::-1], [c[1] for c in costs][::-1], color=[(GREEN if c[2] else BLUE) for c in costs][::-1], height=.62)
for i, c in enumerate(costs[::-1]):
    plt.text(c[1] + .8, i, f"{c[1]:.1f}", va="center", color=INK, fontsize=10)
plt.grid(axis="x"); plt.grid(axis="y", visible=False)
plt.title("Processor time per request in ms, base speed, 15 December 2026", pad=26)
plt.legend([plt.Rectangle((0, 0), 1, 1, color=BLUE), plt.Rectangle((0, 0), 1, 1, color=GREEN)], ["sign-in service", "payment service"], ncol=2, loc="lower left", bbox_to_anchor=(-.02, 1.0), fontsize=10)
save("costs")

capacity = json.loads((DATA / "capacity.json").read_text())
fig, axes = plt.subplots(1, 2, figsize=(8.6, 3.9))
for ax, service, title, limit in ((axes[0], "backend-auth", "Sign-in service", 300), (axes[1], "backend-payments", "Payment service", 200)):
    for c in capacity:
        if c["service"] == service:
            fast = c["measured_at"] < "2026-12-15T12"
            for j, level in enumerate(c["detail"]["levels"]):
                ax.plot([s["offered"] for s in level], [s["p95_ms"] for s in level], "-o", ms=4, lw=1.5, color=ORANGE if fast else BLUE, alpha=.75,
                        label=("turbo speed, first attempt" if fast else "base speed, used for planning") if j == 0 else None)
    ax.axhline(limit, color=MUTED, ls="--", lw=1)
    ax.set_title(f"{title}, objective {limit} ms (dashed)"); ax.set_xlabel("standard requests per second on one pod"); ax.set_ylabel("P95 in ms"); ax.set_ylim(0, 660)
axes[0].legend(fontsize=9, loc="upper left")
axes[0].set_ylim(0, 720)
save("capacity")

start = json.loads((ROOT / "data/results/checks/pod-start-20261215T151244Z.json").read_text())
plt.figure(figsize=(8.6, 2.9))
rows = [("Sign-in, quiet", start["backend-auth"]["quiet"]), ("Sign-in, busy", start["backend-auth"]["busy"]), ("Payment, quiet", start["backend-payments"]["quiet"]), ("Payment, busy", start["backend-payments"]["busy"])]
for i, (_, v) in enumerate(rows[::-1]):
    plt.plot(v, [i] * len(v), "o", color=BLUE, alpha=.55, ms=7, mec="white")
    m = statistics.median(v)
    plt.plot([m, m], [i - .28, i + .28], color=ORANGE, lw=3)
    plt.text(m, i + .33, f"{m:.1f}", color=INK, ha="center", fontsize=9.5)
plt.yticks(range(4), [r[0] for r in rows][::-1]); plt.ylim(-.5, 3.8); plt.xlim(0, 13); plt.grid(axis="x"); plt.grid(axis="y", visible=False)
plt.title("Seconds until a new pod serves requests; each dot is one start, the bar is the median")
save("podstart")

agree = json.loads((ROOT / "data/results/checks/agreement-20261215T152039Z.json").read_text())
fig, axes = plt.subplots(1, 2, figsize=(8.6, 3.3), sharey=True)
for ax, (service, title) in zip(axes, (("backend-auth", "Sign-in service"), ("backend-payments", "Payment service"))):
    p = agree[service]["percentiles"]
    for k, (key, label, colour) in enumerate((("ours_ms", "Kavach, every request", BLUE), ("prometheus_ms", "Prometheus, estimated from buckets", ORANGE))):
        for i, q in enumerate(("50", "95", "99")):
            v = p[q][key]
            ax.bar(i + (k - .5) * .38, v, width=.35, color=colour, label=label if i == 0 else None)
            ax.text(i + (k - .5) * .38, v + 6, f"{v:.0f}", ha="center", fontsize=9.5, color=INK)
    ax.set_xticks(range(3), ["P50", "P95", "P99"]); ax.set_title(title)
axes[0].set_ylabel("ms"); axes[0].legend(fontsize=9, loc="upper left")
save("agreement")

recorded = defaultdict(list)
for line in (DATA / "collected-day-1.tsv").read_text().splitlines():
    if line.strip():
        x = line.split("\t")
        recorded[x[0]].append((float(x[3]) / float(x[2]), int(x[5])))
fig, axes = plt.subplots(2, 1, figsize=(8.6, 4.4), sharex=True, gridspec_kw={"height_ratios": [3, 1.3]})
for service, label, colour in (("backend-payments", "payment service", GREEN), ("backend-auth", "sign-in service", BLUE)):
    v = recorded[service]
    t = [i * 5 / 60 for i in range(len(v))]
    axes[0].plot(t, [a for a, _ in v], color=colour, lw=1.6, label=label)
    axes[1].step(t, [b for _, b in v], color=colour, lw=2, where="post")
axes[0].set_title("Demand in standard requests per second"); axes[0].legend(ncol=2, fontsize=10, loc="upper right")
axes[1].set_title("Ready pods, chosen by the HPA used during collection"); axes[1].set_yticks([1, 2, 3]); axes[1].set_ylim(.6, 3.2); axes[1].set_xlabel("minutes")
save("recorded")
print("charts drawn")
