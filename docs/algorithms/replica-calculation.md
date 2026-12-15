# Replica calculation

**Code:** [capacity.py](../../ai/src/kavach_ai/domain/policies/capacity.py), [decision.py](../../ai/src/kavach_ai/domain/policies/decision.py)

## Formula

`pods = ceil(demand / (capacity × (1 − headroom)))`

**Demand** is the larger of the measured and the forecast demand. **Capacity** is 80% of the highest rate at which
one pod kept the latency objective, taken as the median of repeated measurements.

## Simple explanation

How many cashiers does a shop need? Divide the customers by what one cashier can serve in comfort, keep a
little spare, and round up.

## Steps

1. Refuse to decide on old measurements.
2. Calculate the pods needed now, and those needed for the forecast. Take the larger number.
3. If answers are slow while processors are busy, ask for more whatever the formula says.
4. Keep the result between the smallest and the largest allowed number, and inside the resource budget.
5. **Up:** at once, at most 4 pods per decision, or 2 while the workload looks unusual. Not when the database is
   the bottleneck, or when pods cannot start.
6. **Down:** one pod per decision, and only if the need stayed lower for a whole minute, measurements are
   complete, latency is fine and the last change is at least three windows ago.
7. Write down the decision, its inputs and its reasons.

## Example

Demand 90, capacity 50, headroom 10%: 90 / 45 = 2 pods. In floating point the division gives
2.0000000000000004, which must not become 3, so the value is rounded to nine places first.
Forecast 130: 130 / 45 = 2.9 → 3 pods, so one pod is added before the customers come.

## Complexity

O(1), apart from looking at the last 12 to 24 needs.

## Verification

[test_policies.py](../../ai/tests/test_policies.py) covers each rule. For many demands it checks that the
chosen pods have enough room and that one pod fewer would not.

## Limitations

- It assumes that two pods serve twice as much as one. A shared database or processor breaks this, which the
  comparison with measured capacity at several pod numbers has to show.
- A forecast can add pods but never remove needed ones, so a forecast that is too high costs pods.

## Why this method

A model that outputs a number of pods directly would be impossible to check by hand. Here the model only
forecasts demand, and everything after it is arithmetic (see [ADR 0008](../adr/0008-demand-forecast-then-policy.md)).
