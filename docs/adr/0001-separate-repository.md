# 0001 — Separate repository

**Status:** accepted, 2026-12-15

**Context.** The earlier prototype (`Kavach-Ai`) is complete, with a committed 120-run study. The new
direction changes the application, data policy and research questions.

**Decision.** Build in a new repository. The prototype is read-only. Ideas may be re-implemented here, but
its data and trained models are not reused: they came from a synthetic service and simulated telemetry.

**Alternatives.** A branch (histories and evidence would mix) or a subfolder (weak separation).

**Consequence.** Some plumbing is written twice. In return, every number here traces to the new system.
