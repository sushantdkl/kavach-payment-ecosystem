# Results of the earlier prototype, for comparison

Copied unchanged from the `Kavach-Ai` repository at commit `34dbaef`. The original is complete and is
still the authority; these are copies so that you need only this folder.

**These are not results of the new system.** The prototype's payment service used a SHA-256 loop and an
injected 2 ms wait, and its deployed forecaster was trained on simulated measurements. Use the numbers to
describe what was learned, never as the new system's baseline or as training data
([ADR 0001](../../docs/adr/0001-separate-repository.md)).

| Folder | Contents |
|---|---|
| `final-results/` | The 126-attempt study: `comparison.md` first, then `runs.csv` and charts; sensitivity analysis |
| `early-results/` | Pilot runs and the capacity measurement |
| `models/` | Forecast, transfer, pattern and transformer evaluations |
| `gates/` | Checks passed before SHADOW and ACTIVE modes |
| `thesis/` | Final thesis document and its figures |
| `notes/` | Results notes, decisions, protocol and limitations |

## Headline

| Kavach compared with | p95 latency | SLO-violation time | Pod-seconds |
|---|---|---|---|
| Tuned HPA | 1,139 ms lower | 22.6 s lower | 222 more |
| Four static pods | 348 ms higher | 4.8 s higher | 82 fewer (not significant) |
