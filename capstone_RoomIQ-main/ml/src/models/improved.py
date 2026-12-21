"""Phase-2 improved models for RoomIQ (additive; the Phase-1 pipeline is untouched).

Changes vs Phase-1 (selection is done on the VALIDATION split only):
- Temperature / humidity: predict the *change* (target - current) instead of the
  absolute value, using a small Ridge on recent-trend features. A tree model on
  absolute values cannot extrapolate outside the training range; a delta model can.
- Occupancy: HistGradientBoosting (balanced) with a decision threshold tuned on validation.
"""

from typing import Dict, List
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, RegressorMixin
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import Ridge
from sklearn.metrics import f1_score


class TrendDeltaRegressor(BaseEstimator, RegressorMixin):
    """y(t+h) = x(t) + Ridge(d1, d5, d10), with d* = recent changes of the same sensor."""

    def __init__(self, sensor_column: str = "Temperature", alpha: float = 1.0):
        self.sensor_column = sensor_column
        self.alpha = alpha

    def _trend(self, X: pd.DataFrame) -> pd.DataFrame:
        c = self.sensor_column
        return pd.DataFrame({
            "d1": X[c] - X[f"{c}_lag_1m"],
            "d5": X[f"{c}_diff_5m"],
            "d10": X[f"{c}_diff_10m"],
        })

    def fit(self, X: pd.DataFrame, y):
        self.ridge_ = Ridge(alpha=self.alpha).fit(self._trend(X), np.asarray(y) - X[self.sensor_column].to_numpy())
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        return X[self.sensor_column].to_numpy().astype(float) + self.ridge_.predict(self._trend(X))


class ThresholdedClassifier(BaseEstimator):
    """Wraps a probabilistic classifier with a validation-tuned decision threshold."""

    def __init__(self, base=None, threshold: float = 0.5):
        self.base = base
        self.threshold = threshold

    def fit(self, X, y):
        self.base_ = self.base.fit(X, y)
        return self

    def predict_proba(self, X):
        return self.base_.predict_proba(X)

    def predict(self, X):
        return (self.predict_proba(X)[:, 1] >= self.threshold).astype(int)


def create_hgb_occupancy() -> HistGradientBoostingClassifier:
    return HistGradientBoostingClassifier(
        max_depth=4, learning_rate=0.05, max_iter=200,
        class_weight="balanced", random_state=42,
    )


def tune_threshold(y_val, proba_val, grid: List[float] = None) -> float:
    grid = grid if grid is not None else list(np.arange(0.1, 0.9, 0.02))
    scores = [f1_score(y_val, proba_val >= t) for t in grid]
    return float(grid[int(np.argmax(scores))])


def select_alpha(model_cls, X_tr, y_tr, X_val, y_val, sensor: str, alphas=(1.0, 10.0, 100.0, 1000.0)) -> float:
    """Pick Ridge alpha by validation MAE only."""
    best, best_mae = alphas[0], np.inf
    for a in alphas:
        m = model_cls(sensor_column=sensor, alpha=a).fit(X_tr, y_tr)
        mae = float(np.mean(np.abs(np.asarray(y_val) - m.predict(X_val))))
        if mae < best_mae:
            best, best_mae = a, mae
    return best
