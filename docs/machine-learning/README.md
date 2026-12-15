# Machine learning in Kavach

The models answer two questions. Everything else is arithmetic that can be checked by hand.

| Question | Methods compared | Used for |
|---|---|---|
| How much demand will arrive when a new pod would be ready? | last value, moving average, EWMA, Random Forest, XGBoost | the number of pods |
| Is this mix of requests unusual? | robust distance, Isolation Forest | a safeguard, never an accusation |

1. [Data](data.md): what is recorded, and how it is split
2. [Forecasting](forecasting.md): features, target, training and metrics
3. [Unusual workloads](unusual-workloads.md)
4. [Retraining](retraining.md): when models are trained, promoted and withdrawn

Why these methods and not a deep network: [methodology](../research/machine-learning-methodology.md).
