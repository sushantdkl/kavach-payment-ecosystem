# Limitations

- Local single-host Kubernetes shares resources with the desktop and generator.
- Synthetic receipt-based API does not model durable accounting or database locks.
- CPU/IO work is controlled artificial work; generalisation requires other apps.
- Literature claims rest on verified records, but most papers were reviewed at
  abstract level; full-text methodological review remains outstanding
  (SOURCES.md). The unnamed 2026 LLM paper is identified (Duman & Eken, 2026)
  and cited at title level only.
- Capacity (50 RPS/pod), Static N=4 and tuned HPA at 60% CPU are calibrated on
  this host and on mains power (D011, D015). The planning capacity proved
  conservative: four static pods kept the median p95 near 9 ms, with no SLO
  violation, even at 300 RPS in the final comparison.
- Models refitted on measured data showed no skill over last value, because the
  chronologically first (training) runs contained no bursts. H1 on measured
  data rests on the simulation-trained deployed forecaster (20.7-33.6% MAE
  skill on unseen measured runs).
- The pattern classifier is trained on simulated measurement (D024). Its
  macro-F1 falls from 0.85 on held-out generated families to 0.65 on the eight
  canonical scenarios (simulated) and 0.49-0.59 on measured runs.
- Collector `current_rps` counts completed requests. Under saturation it
  under-reports offered demand, which is why the policy adds emergency reactive
  scale-up on an SLO or CPU breach. Client-side and server-side error shares can
  differ widely when failures occur in transport.
- Repetitions reuse one trace per scenario (seed 240005). They measure system
  variance, not variance across request mixes.
- Unattended runs depend on sustained mains power; battery operation
  invalidates runs by design (D015, D019).

Samples recorded in `scrape_transition_indices` (D017) have complete resource
telemetry but under-counted application telemetry, because Prometheus had not
yet discovered a pod that Kubernetes already reported ready, or still listed one
it had removed. These samples are bounded to one scrape interval either side of
a replica change and are retained rather than dropped. Analysis of RPS, error
rate and latency must exclude them; averaging across them would understate
offered load at exactly the moments when a strategy scales, which would flatter
whichever strategy scales most often.

Strategy-correlated invalidity (D036). On this host, a single saturated pod
under the 180 RPS flash can drive the load generator past its 100 ms scheduling
bound. When tuned HPA stalls at one replica (observed in 2 of 5 flash attempts
on 2026-09-26), the resulting drops invalidate the run. Valid runs can therefore
under-represent a strategy's worst behaviour. Report invalid attempts per
strategy and cause next to every comparison, and treat any strategy whose
failures are disproportionately invalid as having an optimistic valid-run
estimate.

Probe design of the system under test (D037). The liveness and readiness probes
use `/health` on the single Uvicorn worker that also serves business traffic.
Under saturation the pod turns unready, which tuned HPA sets aside, and can be
restarted by its liveness probe. These behaviours are part of the frozen system
under test and identical for every strategy. They reward strategies that avoid
saturating a pod, and would differ with a dedicated health port.

Dropped offers are attributed (D037). Latency percentiles exclude offers that
could not be dispatched while the service was failing; those offers are counted
in the error fraction instead, so latency alone understates the failing
strategy's user impact.
