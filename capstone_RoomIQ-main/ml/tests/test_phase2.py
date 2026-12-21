"""Tests for Phase-2 additions (improved models, anomaly detector, policy comparison)."""
import numpy as np
import pandas as pd
import pytest

from src.analysis.anomaly import JumpDetector, episodes, synthetic_injection_test, SENSORS
from src.analysis.policy_comparison import _switches, summarise
from src.models.improved import TrendDeltaRegressor, ThresholdedClassifier, tune_threshold


def _frame(n=300, seed=0):
    rng = np.random.default_rng(seed)
    cols = {}
    for s in ["Temperature", "Humidity", "Light", "CO2", "HumidityRatio"]:
        base = np.cumsum(rng.normal(0, 0.05, n)) + (20 if s == "Temperature" else 30)
        cols[s] = base
        cols[f"{s}_lag_1m"] = np.r_[base[0], base[:-1]]
        cols[f"{s}_diff_5m"] = base - np.r_[[base[0]] * 5, base[:-5]]
        cols[f"{s}_diff_10m"] = base - np.r_[[base[0]] * 10, base[:-10]]
    return pd.DataFrame(cols)


def test_trend_regressor_extrapolates_beyond_training_range():
    X = _frame()
    y = X["Temperature"] + 0.1
    m = TrendDeltaRegressor("Temperature", alpha=1.0).fit(X, y)
    X2 = X.copy()
    X2["Temperature"] += 10  # far outside the training range
    pred = m.predict(X2)
    assert np.all(pred > X["Temperature"].max()), "delta model must follow level shifts (trees cannot)"


def test_threshold_tuning_returns_value_in_grid():
    y = np.array([0, 0, 1, 1, 1, 0])
    p = np.array([0.1, 0.2, 0.9, 0.8, 0.7, 0.3])
    t = tune_threshold(y, p)
    assert 0.1 <= t <= 0.9


def test_thresholded_classifier_respects_threshold():
    from sklearn.linear_model import LogisticRegression
    X = pd.DataFrame({"a": [0, 1, 2, 3, 4, 5]})
    y = [0, 0, 0, 1, 1, 1]
    lo = ThresholdedClassifier(LogisticRegression(), 0.01).fit(X, y).predict(X).sum()
    hi = ThresholdedClassifier(LogisticRegression(), 0.99).fit(X, y).predict(X).sum()
    assert lo >= hi


def test_jump_detector_flags_injected_jump_and_not_clean_data():
    X = _frame(500)
    det = JumpDetector(k=2.0).fit(X)
    clean_rate = det.score(X, pd.Series(pd.date_range("2015-01-01", periods=len(X), freq="min")))["is_anomaly"].mean()
    assert clean_rate < 0.05
    res = synthetic_injection_test(det, X, k_sigma=5.0, n=40)
    assert res["recall"] > 0.9


def test_episodes_group_consecutive_flags():
    ts = pd.date_range("2015-01-01", periods=30, freq="min")
    flags = np.zeros(30, bool)
    flags[[3, 4, 5, 20]] = True
    df = pd.DataFrame({"timestamp": ts, "anomaly_score": np.arange(30.0), "is_anomaly": flags,
                       "driver": "CO2", "driver_z": 5.0})
    assert len(episodes(df, gap_minutes=5)) == 2


def test_switch_counter_and_energy_proxy():
    on = np.array([0, 1, 1, 0, 0, 1], dtype=bool)
    assert _switches(on) == 3
    s = summarise("x", on, 60.0, np.array([0, 1, 1, 0, 0, 1]))
    assert s["energy_proxy_kwh"] == pytest.approx(3 / 60 * 60 / 1000)
    assert s["on_while_vacant_minutes"] == 0 and s["occupied_while_off_minutes"] == 0


def test_phase2_api_routes_serve_reports_or_explicit_404():
    from fastapi.testclient import TestClient
    from src.api.main import create_app
    with TestClient(create_app()) as client:
        for ep in ("model-comparison", "policy-comparison", "anomalies"):
            r = client.get(f"/api/phase2/{ep}")
            assert r.status_code in (200, 404)
            if r.status_code == 200:
                assert r.json()["system_label"] == "DATASET REPLAY / SIMULATION"
            else:
                assert "not generated" in r.json()["detail"]
