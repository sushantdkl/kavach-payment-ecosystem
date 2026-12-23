# Automatic retraining

**Code:** [learning.py](../../ai/src/kavach_ai/domain/policies/learning.py), [trainer.py](../../ai/src/kavach_ai/bootstrap/trainer.py)

The trainer is a separate pod with low priority. It looks every minute, and it can never slow a payment down more than
its processor limit allows.

## When

Only if at least one hour of new windows exists, and then for the first of these reasons. A window counts only if it
could teach: it belongs to a valid collection run, or to ordinary operation in which something arrived.

1. there is no model yet
2. live forecasts are 1.5 times worse than promised
3. two hours of new windows exist
4. six hours have passed
5. an operator asked (this needs no new data, but waits like the others while something is measured)

It waits while anything is measured: a comparison, a capacity or cost measurement, and a whole collection campaign,
because the experiment client marks its session as a pause. Training on the laptop that serves the measured pods
would disturb them. The minutes after a campaign ends are therefore when the first training on its data happens.

The models page says which of these applies at the moment: training, waiting for a named measurement, not enough
new windows (with the count), or up to date. It reads the database with the trainer's own rule
(`GET /v1/services/{service}/training-status`).

## Who wins

A new model is the *challenger*. It replaces the *champion* only if, on data **neither has seen**:

- its MAE is at least 3% lower, and
- it does not miss more of rising demand, and
- it is not more than 5% worse on any kind of demand, and
- every kind of demand was present in training, choosing and testing.

It also has to beat the best simple rule in the same way. If it fails, it is kept with the reasons. A failed training
changes nothing.

## Life of a model

`shadow → champion → retired`, or `rejected`. Every version stays stored with its data range, settings, library
versions, errors and SHA-256. An operator can go back to the previous one with one button.

Files are stored as skops or XGBoost JSON. A pickle file could run code when it is opened, so none is used.

## When a model is wrong in practice

Every forecast is compared later with what happened. If the last five minutes were more than 20% worse than "nothing
changes", Kavach ignores the model and only reacts, until the model is good again. Without a model it reacts too, so
the platform never depends on machine learning.
