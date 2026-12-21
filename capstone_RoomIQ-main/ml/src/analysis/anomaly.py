"""Sensor-jump anomaly detection for RoomIQ (robust threshold on 1-minute changes).

Why not Isolation Forest? It was tried first and rejected: on synthetic spike injection its
recall stayed at roughly 12-22% even for +10 sigma spikes (see reports/phase2_anomalies.json,
field `rejected_baseline_isolation_forest`). A per-sensor robust threshold on the 1-minute
change is simpler, explainable and detects such jumps.

The UCI dataset has NO anomaly labels. Quality is therefore reported as (a) flag rates on
real splits and (b) a clearly-labelled SYNTHETIC injection test. Neither is a claim about
real faults. Light is excluded because lamp switching is legitimate, not a fault.
"""
from typing import Dict, List
import numpy as np
import pandas as pd

SENSORS = ["Temperature", "Humidity", "CO2", "HumidityRatio"]


class JumpDetector:
    """Flag a minute when a sensor's 1-minute change exceeds k x the 99th percentile of
    |change - median| seen in the TRAINING period (so k=1 flags ~1% of training minutes)."""

    def __init__(self, k: float = 1.5):
        self.k = k

    def _d1(self, X: pd.DataFrame, s: str) -> pd.Series:
        return X[s] - X[f"{s}_lag_1m"]

    def fit(self, X_train: pd.DataFrame) -> "JumpDetector":
        self.med_, self.scale_ = {}, {}
        for s in SENSORS:
            d = self._d1(X_train, s)
            self.med_[s] = float(d.median())
            self.scale_[s] = max(float(np.quantile(np.abs(d - self.med_[s]), 0.99)), 1e-9)
        return self

    def z(self, X: pd.DataFrame) -> pd.DataFrame:
        return pd.DataFrame({s: (self._d1(X, s) - self.med_[s]) / self.scale_[s] for s in SENSORS})

    def score(self, X: pd.DataFrame, dates: pd.Series) -> pd.DataFrame:
        z = self.z(X)
        top = z.abs().idxmax(axis=1)
        mx = z.abs().max(axis=1)
        return pd.DataFrame({
            "timestamp": pd.to_datetime(dates).values,
            "anomaly_score": mx.values,
            "is_anomaly": (mx >= self.k).values,
            "driver": top.values,
            "driver_z": [float(z.loc[i, c]) for i, c in zip(z.index, top)],
        })


def episodes(scored: pd.DataFrame, gap_minutes: int = 10) -> List[Dict]:
    f = scored[scored["is_anomaly"]].copy()
    if f.empty:
        return []
    grp = (f["timestamp"].diff() > pd.Timedelta(minutes=gap_minutes)).cumsum()
    res = []
    for _, g in f.groupby(grp):
        r = g.loc[g["anomaly_score"].idxmax()]
        res.append({"start": str(g["timestamp"].min()), "end": str(g["timestamp"].max()),
                    "minutes_flagged": int(len(g)), "peak_score": float(r["anomaly_score"]),
                    "driver": str(r["driver"]), "driver_z": float(r["driver_z"])})
    return sorted(res, key=lambda e: -e["peak_score"])


def synthetic_injection_test(det: JumpDetector, X: pd.DataFrame, k_sigma: float, n: int = 200, seed: int = 7) -> Dict:
    """Add a jump of `k_sigma` x (training std of the sensor level) to n random rows of a COPY."""
    rng = np.random.default_rng(seed)
    Xc = X.copy()
    idx = rng.choice(len(Xc), size=n, replace=False)
    cols = rng.choice(SENSORS, size=n)
    for i, c in zip(idx, cols):
        Xc.iloc[i, Xc.columns.get_loc(c)] += k_sigma * X[c].std()
    z = det.z(Xc).abs()
    hit = np.array([z.iloc[i][c] >= det.k for i, c in zip(idx, cols)])
    per = {s: float(hit[cols == s].mean()) for s in SENSORS if (cols == s).any()}
    return {"injected": int(n), "jump_size_in_level_std": k_sigma, "recall": float(hit.mean()),
            "recall_per_sensor": per,
            "note": "SYNTHETIC jumps added to a copy of Test Set 2. Not evidence of real fault detection."}
