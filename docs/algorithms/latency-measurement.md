# Latency measurement

**Code:** [observations.py](../../backend/src/kavach_pay/infrastructure/monitoring/observations.py),
[pods.py](../../ai/src/kavach_ai/infrastructure/telemetry/pods.py)

## Formula

`latency = time when the answer was finished − time when the request arrived`

## Simple explanation

Each pod looks at a clock when a request arrives and again when it has answered. The difference is
written into a list that keeps the latest requests. Every five seconds Kavach asks each pod for what is
new in its list.

## Steps

1. Read `perf_counter_ns()` on arrival. This clock only runs forward. The normal clock can be corrected
   backwards, which would give negative durations.
2. Read it again when the last byte of the answer was sent, and also after an error or a timeout.
3. Append `(number, finished_ms, duration_µs, endpoint, status)` to a bounded buffer.
4. Kavach asks for everything after the last number it has seen. A gap in the numbers is reported as `lost`.

## Example

A request arrives at 1,000,000,000 ns and is finished at 1,042,700,000 ns: 42,700,000 ns = 42.7 ms.

## Complexity

O(1) time and memory per request. Reading costs O(buffer size) every five seconds.

## Verification

[test_observations.py and the other backend tests](../../backend/tests) compare the number of observations
with the Prometheus counters of the same requests. Prometheus stays fully in use: the same measurement goes
into its histogram.

## Limitations

- The buffer is bounded. Requests that do not fit between two readings are lost, and `lost` says how many.
- A request that waits in the network before the pod accepts it is invisible here. Experiments therefore
  also measure on the customers' side, counted from the planned moment.
- A pod that is deleted takes its unread observations with it. The window is then marked incomplete.

## Why our own

A Prometheus histogram keeps only counts per bucket, so exact percentiles cannot be recovered from it.
