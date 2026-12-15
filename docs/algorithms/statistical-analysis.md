# Statistical analysis

**Code:** [descriptive.py](../../ai/src/kavach_ai/domain/statistics/descriptive.py), [series.py](../../ai/src/kavach_ai/domain/statistics/series.py),
[accuracy.py](../../ai/src/kavach_ai/domain/statistics/accuracy.py)

## Formulas

| Name | Formula | Question it answers |
|---|---|---|
| Mean | `Σx / n` | What is usual? |
| Standard deviation | `√(Σ(x − mean)² / n)` | How far do values spread? |
| Variability | `deviation / mean` | Is the spread large for this level? |
| Growth | `(now − before) / max(before, floor)` | How fast did it change? |
| Slope | `Σ(i − ī)(x − x̄) / Σ(i − ī)²` | How much per window does it climb? |
| EWMA | `s = αx + (1 − α)s` | What is the level, newest first? |
| Autocorrelation | `Σ(x[t] − m)(x[t − lag] − m) / Σ(x[t] − m)²` | Does it repeat? |
| MAE | `Σ│a − f│ / n` | How wrong is a forecast usually? |
| RMSE | `√(Σ(a − f)² / n)` | The same, with large misses counting more |
| sMAPE | `mean(200 × │a − f│ / (│a│ + │f│))` | How wrong in percent? |
| Shortfall | `mean(max(a − f, 0))` | How much demand was not expected? |

## Simple explanation

These are the words in which the later steps speak. Each is a small function that takes a list and returns
a number, and each refuses an empty list or a value that is not a number.

## Example

Demand 10, 12, 11, 15. Mean 12. Squared distances 4, 0, 1, 9, so the deviation is √(14 / 4) = 1.87 and the
variability 0.16. Slope: (−1.5×−2 − 0.5×0 + 0.5×−1 + 1.5×3) / 5 = 7 / 5 = 1.4 per window.
If 12 had been forecast every time: MAE (2 + 0 + 1 + 3) / 4 = 1.5 and shortfall 3 / 4 = 0.75.

## Complexity

O(n) each. The search for a repeating period is O(n²) over at most 180 windows.

## Verification

Means, deviation, slope and autocorrelation are compared with NumPy in the tests, the rest with results worked
out by hand.

## Limitations

- sMAPE is large and unstable when demand is close to zero, so it is reported but never decides.
- The slope assumes equally spaced windows. Missing windows end the history instead of being filled in.

## Why our own

The formulas are short, the controller needs no large library, and every one can be explained on paper.
Division always has a floor, because 1 → 3 requests is not "200% growth" in any useful sense.
