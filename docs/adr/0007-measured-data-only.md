# 0007 — Measured data only, with recorded origin

**Status:** accepted, 2026-12-15

**Decision.** Models train only on telemetry from this platform executing real operations. Every run has a
manifest: origin (`controlled` or `organic`), workload file and hash, seed, image digests, git commit,
start and end time, host state, validity and reason. Raw files are never edited; their hashes are committed.

**What "real" means here.** The operations, database work and measurements are real. The *customers* in
controlled runs are scripted. Every chart and table says so.

**Consequence.** Simulation may check controller code for bugs, but no simulated number enters training or
results.
