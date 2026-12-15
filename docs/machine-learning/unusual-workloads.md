# Unusual workloads

**Code:** [unusual.py](../../ai/src/kavach_ai/domain/unusual.py), [train.py](../../ai/src/kavach_ai/application/use_cases/train.py)

**Question:** does the mix of requests differ from the usual one? High demand alone is *not* unusual. A festival sale
with ordinary payments must pass.

## Features

Share of refused answers, share of errors, distance from the usual mix of endpoints, growth in 15 seconds, and
variability in one minute. Three windows are judged together, and at least ten answers are needed.

The distance is half the sum of `|share now − usual share|`: 0 is the same mix, 1 has nothing in common.

## Two methods

- **Robust distance.** How far is each feature from its median, measured in typical deviations? The largest counts.
  It can be explained in one sentence.
- **Isolation Forest.** Random cuts separate strange points sooner than ordinary ones. It is used only if its F1
  score on the choosing part is better than that of the simple method.

Both learn from **normal windows only**. The plan of a run says which minutes were attack-like. These labels serve
to choose and to judge, never to learn. The threshold allows about one false flag per hour of normal traffic.

## What a flag does

Kavach adds at most two pods at a time instead of four, and the dashboard shows it. It blocks nobody, does not
accuse anybody, and ordinary customers still get more pods. "Unusual" is a fact about the mix of requests. "Attack"
would be a claim about intentions, which these numbers cannot support.

## How it is judged

Precision, recall, F1 and false flags per hour, on runs with passwords that fail (`attack_credentials`) and with
requests for payment links that do not exist (`attack_probing`), against runs with honest flash crowds. These runs
only ever reach our own cluster. Real attacks vary more, so the figures are optimistic.
