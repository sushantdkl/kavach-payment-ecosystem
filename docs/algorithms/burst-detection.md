# Burst detection

**Code:** [burst.py](../../ai/src/kavach_ai/domain/policies/burst.py)

## Formula

Rules on the distance from the [baseline](workload-baseline.md), tried in this order:

| Shape | Rule |
|---|---|
| Recurring | demand became unusual at least 3 times, and the autocorrelation has a peak of 0.5 or more |
| Sustained | unusual for 12 windows (one minute) in a row |
| Ramp | the means of three consecutive 15-second parts rise, the slope over 45 s exceeds 3 bands, and the last 10 s grew by less than half |
| Spike | unusual now, and not yet a third below its top |
| Recovering | was unusual within the last minute, or has fallen a third below its top |
| Oscillating | variability of the last minute above 0.25 |
| Steady | none of these |

## Simple explanation

It gives the recent picture of demand a name, in the way a person would describe the line on a chart.

## Example

Baseline 20, band 2. Demand goes 20, 21, 20, 60. The distance is 20 bands and growth against 10 seconds earlier
is (60 − 21) / 21 = 1.9, so it is a spike. One minute later, still at 60, it is sustained.

## Complexity

O(n) over at most 180 windows. The search for a period is O(n²) and runs only after three bursts.

## Verification

One test case for every shape.

## Limitations

- **It never says "attack".** A popular concert and a flood can have the same shape. Intent cannot be seen in it.
- A spike is recognised when it has started, not before.
- The limits were chosen by reasoning and not tuned on the test runs.

## Why rules

Each answer can be explained in one sentence, and no labelled examples are needed. The shape is information
for people. The number of pods follows from demand and forecast.
