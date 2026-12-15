# 0006 — Health and metrics on a separate port and thread

**Status:** accepted, 2026-12-15

**Context.** In the prototype, readiness shared the worker that served customers. A saturated pod failed
readiness, HPA set it aside, and scaling stalled. Much of Kavach's measured advantage came from that. It
was a property of the test service as well as of HPA.

**Decision.** Liveness and metrics are served from their own thread on port 9000. Readiness there reports
start-up, shutdown and database reachability, not load.

**Consequence.** HPA is a stronger, fairer baseline, so Kavach may show a smaller advantage than before.
That is the point. An overloaded pod keeps receiving traffic, so requests need timeouts and a concurrency
limit.
