# Workload baseline

**Code:** [baseline.py](../../ai/src/kavach_ai/domain/policies/baseline.py)

## Formula

`mean ← mean + α(x − mean)` and `variance ← (1 − α)(variance + α(x − mean)²)` with α = 2 / 121, which is about
ten minutes of memory. `distance = (x − mean) / band`, where `band = max(deviation, 10% of mean, 1)`.

## Simple explanation

Kavach remembers what demand has lately been like. A new value is compared with that memory: three bands
or more away is unusual.

## Steps

1. For the first 60 windows only learn, judge nothing.
2. Afterwards calculate the distance of each new window.
3. Within three bands: learn from it. Beyond: count it, but do not learn, so a burst cannot become "normal".
4. If demand stays at the new level for 30 minutes, and is not marked suspicious, move the baseline there.

## Example

Mean 20, deviation 1. The band is max(1, 2, 1) = 2. Demand 24 has a distance of 2 and is learned. Demand 40 has
a distance of 10 and is not.

## Complexity

O(1) time and memory per window.

## Verification

Tests check that it finds the level and spread of a noisy series, that a burst does not redefine normal, and
that suspicious windows never do.

## Limitations

- After a restart of Kavach the baseline is rebuilt from the stored windows.
- It knows no time of day or weekday. That would need weeks of data, which this study does not have.

## Why this method

A fixed threshold would be wrong for every other service. The 10% floor is there because a perfectly steady
service has a deviation near zero, and then any change at all would count as unusual.
