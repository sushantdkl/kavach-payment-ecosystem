# Current autoscaling systems

Facts come from official documentation read on 15 December 2026. Versions change, so re-check before
submission.

| System | What it changes | Signal | Predictive? | Important limit |
|---|---|---|---|---|
| Kubernetes HPA | Replica count | CPU, memory, custom, external | No | Unready pods are set aside; 10% tolerance by default |
| Kubernetes VPA | CPU and memory requests | Usage history | Recommends from history | Installed separately; may evict pods |
| KEDA | Replica count, via HPA | Event sources such as queues, Prometheus queries | Not by default | Feeds HPA, so HPA timing still applies |
| Node autoscaling | Machines | Unschedulable pods | No | Not applicable to a one-node testbed |
| AWS predictive scaling | Instances | CloudWatch history | Yes | Needs 24 h of data; hourly forecast for 48 h |
| Google predictive autoscaling | Instances | CPU history | Yes | Needs 3 days; ignores patterns under 10 minutes |
| Azure predictive autoscale | Instances | CPU history | Yes | Needs 7 days; scales out only |

## HPA in detail

Desired replicas = `ceil(current × metric / target)`. Example: 4 pods at 90% CPU with a 60% target give
`ceil(4 × 90/60) = 6`. Three settings decide whether it is a fair baseline.

1. **Tolerance** (default 0.1). At 64% against a 60% target the ratio is 1.07, so nothing happens. Newer
   versions allow a per-HPA value.
2. **Behaviour.** Scale-up and scale-down policies limit the rate, and a stabilisation window prevents
   flapping. The scale-down default is 300 seconds.
3. **Readiness.** Unready pods are excluded and then assumed to use 0% when scaling up, which can damp or
   cancel a needed scale-up.

## Vendor predictive scaling

All three clouds learn **daily and weekly cycles** for virtual machines. None is designed to anticipate a
surge that develops in under a minute. Two ideas are worth borrowing: AWS and Azure both offer a
*forecast-only* mode, which is what Kavach calls SHADOW, and all three keep reactive scaling active
underneath.

## VPA is not a baseline

VPA changes how big a pod is; Kavach changes how many there are. Running VPA on CPU beside a controller
that depends on measured capacity per pod would change that capacity during the experiment. It is used at
most once, to suggest resource requests before they are frozen.

## Chosen comparisons

1. Static allocation.
2. HPA on CPU, tuned on calibration runs only.
3. An application-metric baseline: request rate per pod. KEDA or the Prometheus adapter would provide it;
   the choice is made in Phase 3 after measuring the memory cost of each on this laptop.
4. Kavach variants, as listed in the [experiment protocol](../experiments/protocol.md).
