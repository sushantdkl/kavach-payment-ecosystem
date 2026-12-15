"""Random Forest, XGBoost and Isolation Forest, the only places where ML libraries are used.

Models are stored as skops or as XGBoost's own JSON. Neither can run code when it is opened, which
a pickle file could.
"""

import platform
from typing import Any

import numpy as np
import sklearn
import skops.io
import xgboost
from sklearn.ensemble import IsolationForest, RandomForestRegressor

SEED = 2026
# Types inside our own files that skops does not know. Anything else is refused.
TRUSTED = {"sklearn.tree._tree.Tree", "numpy.dtype", "sklearn.ensemble._iforest.IsolationForest"}


def _read(file: bytes) -> Any:
    strange = set(skops.io.get_untrusted_types(data=file)) - TRUSTED
    if strange:
        raise ValueError(f"the model file holds unexpected types: {sorted(strange)}")
    return skops.io.loads(file, trusted=sorted(TRUSTED))


class Forest:
    def __init__(self, model: RandomForestRegressor) -> None:
        self.model = model
        self.model.n_jobs = 1

    def predict_many(self, rows: list[list[float]]) -> list[float]:
        return self.model.predict(np.asarray(rows, dtype=np.float32)).tolist()

    def dump(self) -> bytes:
        return skops.io.dumps(self.model)


class Boosted:
    def __init__(self, model: xgboost.Booster) -> None:
        self.model = model

    def predict_many(self, rows: list[list[float]]) -> list[float]:
        return self.model.inplace_predict(np.asarray(rows, dtype=np.float32)).tolist()

    def dump(self) -> bytes:
        return bytes(self.model.save_raw("json"))


class Isolation:
    """Scores from 0 to 1. Points that a random tree separates quickly score high."""

    def __init__(self, model: IsolationForest) -> None:
        self.model = model

    def predict_many(self, rows: list[list[float]]) -> list[float]:
        return (-self.model.score_samples(np.asarray(rows, dtype=np.float32))).tolist()

    def dump(self) -> bytes:
        return skops.io.dumps(self.model)


class Learners:
    choices: dict[str, list[dict[str, Any]]] = {  # noqa: RUF012
        "random_forest": [
            {"n_estimators": 200, "min_samples_leaf": leaf, "max_features": features}
            for leaf in (5, 20)
            for features in (0.4, 1.0)
        ],
        "xgboost": [
            {"rounds": rounds, "max_depth": depth, "learning_rate": 0.05}
            for depth in (3, 6)
            for rounds in (150, 400)
        ],
    }

    def __init__(self, threads: int = 1) -> None:
        self.threads = threads

    def fit(self, algorithm: str, options: dict, rows: list, targets: list) -> Forest | Boosted:
        x, y = np.asarray(rows, dtype=np.float32), np.asarray(targets, dtype=np.float32)
        if algorithm == "random_forest":
            model = RandomForestRegressor(random_state=SEED, n_jobs=self.threads, **options)
            return Forest(model.fit(x, y))
        settings = {k: v for k, v in options.items() if k != "rounds"}
        settings |= {"objective": "reg:squarederror", "tree_method": "hist", "seed": SEED}
        settings |= {"subsample": 0.8, "colsample_bytree": 0.8, "min_child_weight": 10}
        settings |= {"nthread": self.threads}
        return Boosted(xgboost.train(settings, xgboost.DMatrix(x, y), options["rounds"]))

    def load(self, algorithm: str, file: bytes) -> Forest | Boosted | Isolation:
        if algorithm == "xgboost":
            booster = xgboost.Booster({"nthread": 1})
            booster.load_model(bytearray(file))
            return Boosted(booster)
        model = _read(file)
        return Isolation(model) if algorithm == "isolation_forest" else Forest(model)

    def fit_detector(self, rows: list) -> Isolation:
        model = IsolationForest(n_estimators=200, max_samples=256, random_state=SEED, n_jobs=1)
        return Isolation(model.fit(np.asarray(rows, dtype=np.float32)))

    def versions(self) -> dict[str, str]:
        return {
            "python": platform.python_version(),
            "scikit-learn": sklearn.__version__,
            "xgboost": xgboost.__version__,
            "numpy": np.__version__,
        }
