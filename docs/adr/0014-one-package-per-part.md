# 0014 — Folders follow parts of the system, then layers

**Status:** accepted, 2026-12-15.

**Decision.** `frontend`, `backend`, `ai` and `experiments` are separate programs with their own dependencies, tests
and images. The Python programs use the layers of Clean Architecture: `domain` knows nothing else, `application`
knows `domain`, `infrastructure` and `presentation` know both, and `bootstrap` connects them. The website is grouped
by feature, because a page and its form change together.

**How it is kept.** A test in each Python program reads all imports and fails when an inner layer uses an outer
one or a library. Python packages are named after the product (`kavach_pay`, `kavach_ai`), as the language expects.

**Consequence.** `experiments` may import `kavach_ai`, so that both calculate percentiles with the same code. Nothing
imports `experiments`. `backend` and `ai` never import each other.
