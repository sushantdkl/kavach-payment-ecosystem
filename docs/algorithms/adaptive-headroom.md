# Adaptive headroom

**Code:** [headroom.py](../../ai/src/kavach_ai/domain/policies/headroom.py)

## Formula

```
shortfall   r = max(actual − forecast, 0) / max(forecast, 1)
q             = the (1 − α) percentile of recent shortfalls
headroom    h = q / (1 + q), kept between 5% and 30%
after each    α ← α + 0.02 × (0.05 − missed)        missed: 1 if demand exceeded the plan, else 0
```

This is Adaptive Conformal Inference (Gibbs & Candès, 2021) applied to forecast shortfalls. See
[references.md](../research/references.md).

## Simple explanation

How much spare room a service needs depends on how wrong the forecasts were lately. After good forecasts a
little is enough. After surprises it keeps more. The aim is to be short in at most 5% of windows.

## Example

Forecast 100, actual 112: the shortfall is 0.12. If that is the 95th percentile of recent shortfalls, then
h = 0.12 / 1.12 = 10.7%. With pods that serve 50 safely: 100 / (50 × 0.893) = 2.24, so 3 pods.
A miss moves α from 0.050 to 0.050 + 0.02 × (0.05 − 1) = 0.031, so the next plan uses the 96.9th percentile.

## Complexity

O(n log n) for sorting the recent shortfalls, at most a few hundred.

## Verification

Tests check that it follows the forecast errors, becomes more careful after a miss, and misses about as often
as intended over a long series.

## Limitations

- The first five minutes use a fixed 10%.
- The promise of 5% holds on average over time, not inside every burst.
- Whether it beats a fixed 5% or 10% is a question for the experiments, not something assumed here.

## Why this method

It needs no assumption about how errors are distributed, and a single number, α, shows its state.
