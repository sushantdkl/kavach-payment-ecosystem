# Percentile calculation

**Code:** [percentiles.py](../../ai/src/kavach_ai/domain/statistics/percentiles.py)

## Formula

`rank = ceil(p / 100 × n)`; the percentile is the value at that position of the sorted list, counting from 1
(the nearest-rank method).

## Simple explanation

Put all waiting times in a row, fastest first. P95 is the time that 95 of 100 customers did not exceed. It is
a waiting time that really happened, not an estimate.

## Steps

1. Put the observations of **all pods** into one list.
2. Sort it once.
3. Calculate the rank with exact fractions. With floating-point numbers `99.9 / 100 × 1000` comes out slightly
   above 999, and rounding up would pick the wrong request.
4. Say when there are too few observations: P99 needs at least 100 requests, P95 at least 20.

## Example

Ten requests took 12, 14, 15, 15, 18, 20, 22, 30, 45 and 210 ms.
P50: rank ceil(5) = 5 → 18 ms. P95: rank ceil(9.5) = 10 → 210 ms. P99: rank ceil(9.9) = 10 → 210 ms, marked as
limited.

**Why pods are never averaged.** Pod A served 990 requests in 10 ms, pod B 10 requests in 500 ms. Each pod's P95
is 10 and 500 ms, with an average of 255 ms. Of all 1,000 requests, 990 took 10 ms, so the true P95 is 10 ms.

## Complexity

O(n log n) time for the sort and O(n) memory, for n requests in a window.

## Verification

Tests compare it with NumPy's `inverted_cdf`, which is the same definition, on lists of many
sizes and shapes.

## Limitations

- All observations must be held in memory. At the rates of this project that is a few thousand numbers.
- A percentile of a short window moves a lot when there are few requests.

## Why this method

Other methods interpolate between two requests and so can return a time that nobody waited. Prometheus
interpolates inside a bucket: its answer can be wrong by up to the width of the bucket.
