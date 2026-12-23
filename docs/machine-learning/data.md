# Data

**Code:** [telemetry](../../ai/src/kavach_ai/application/use_cases/control.py), [dataset.py](../../ai/src/kavach_ai/application/dataset.py)

## Where it comes from

Every training example is a measurement of our own running system. Scripted customers send real requests: passwords
are really hashed, payments are really booked. No row is generated, and no public dataset is used.

What *is* designed is when the customers come. A plan fixes the request rate for every second. Arrivals, latency,
processor time and pods are then measured. The thesis must say this plainly.

## One window

Every five seconds and for each service, one row in `kavach.windows`:

- demand in standard requests per second, arrivals, answers, refusals, errors
- mean, P50, P95 and P99 latency, from merged histograms of all pods
- processor time, throttling, memory, time spent waiting for the database
- wanted, starting and ready pods
- how many pods could not be read
- the number of the experiment run, if any

## What is thrown away

| Rule | Why |
|---|---|
| Runs that were not valid | Our own client or the measuring had a problem |
| Windows of comparison and capacity runs | The final judge must never be a teacher |
| Unusual windows in ordinary operation | An attack must not become the new normal |
| Idle windows outside every run, in which nothing arrived | Silence is not demand. Counted, it would start trainings on nothing |
| Examples that cross a gap | "12 windows ago" must always mean one minute ago |

## Splitting

Time decides, never chance. Whole runs stay together:

`oldest 70% → training` · `next 15% → choosing settings` · `newest 15% → testing`

Examples are built after splitting, inside one part, so no history or answer crosses a border. If a kind of demand
has training examples in one part but none in another, the model is not promoted, because it was not judged on it.
Families are counted on examples, not windows: a stretch too short for one example teaches and judges nothing.

A random split would put neighbouring windows into training and test. The error would look small and mean nothing.
