#!/usr/bin/env python
"""Phase-2 analysis: anomaly detection + policy comparison / energy proxy on Test Set 2.
Needs: run_training.py and run_phase2_models.py first.   Usage (from ml/): python run_phase2_analysis.py
"""
import json, sys
from pathlib import Path
import pandas as pd

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from src.features.features import prepare_modeling_split
from src.models.predictor import RoomIQPredictor
from src.control.models import ControlConfig
from src.analysis import anomaly as an
from src.analysis.policy_comparison import compare


def load(name):
    df = pd.read_csv(BASE / "data" / "processed" / name)
    df["date"] = pd.to_datetime(df["date"])
    X, y, _ = prepare_modeling_split(df)
    return df, X, y


def main():
    _, Xtr, ytr = load("training_clean.csv")
    _, X1, y1 = load("test_clean.csv")
    d2, X2, y2 = load("test2_clean.csv")
    reports = BASE / "reports"

    # ---- anomaly detection (threshold chosen on the TRAINING period only) ----
    det = an.JumpDetector(k=2.0).fit(Xtr)
    result = {
        "method": "Per-sensor jump detector: flag a minute when |1-min change| >= 2.0 x the 99th percentile "
                  "of training |change|. Sensors: Temperature, Humidity, CO2, HumidityRatio (Light excluded: "
                  "lamp switching is legitimate).",
        "threshold_k": det.k, "splits": {},
    }
    for name, X, y in (("train", Xtr, ytr), ("test1", X1, y1), ("test2", X2, y2)):
        sc = det.score(X, y["date"])
        ep = an.episodes(sc)
        result["splits"][name] = {"rows": len(sc), "flag_rate_percent": float(sc["is_anomaly"].mean() * 100),
                                  "episodes": len(ep), "top_episodes": ep[:10]}
    result["distribution_shift_note"] = (
        "Test Set 2 flags far more minutes than training/Test 1 because its humidity and CO2 change "
        "faster minute-to-minute than in training (a genuine volatility shift), so the training-derived "
        "threshold is exceeded more often. Flags are 'unusually fast change', not confirmed faults.")
    result["synthetic_injection_tests"] = [an.synthetic_injection_test(det, X2, s) for s in (0.25, 0.5, 1.0, 3.0)]
    result["rejected_baseline_isolation_forest"] = (
        "Isolation Forest (200 trees, contamination 1-2%) was tried first on the same synthetic injections: "
        "recall was only ~12-22% even for +6 to +10 sigma jumps, so it was rejected. (Development-run result.)")
    result["label_note"] = "No ground-truth anomaly labels exist in the dataset; flags are unsupervised."
    (reports / "phase2_anomalies.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    for k, v in result["splits"].items():
        print("anomaly", k, v["rows"], f"flag%={v['flag_rate_percent']:.2f}", "episodes", v["episodes"])
    for t in result["synthetic_injection_tests"]:
        print("synthetic", t["jump_size_in_level_std"], "level-std ->", f"recall={t['recall']:.2f}")

    # ---- policy comparison (v2 forecasts, Test Set 2) ----
    pred = RoomIQPredictor.load(BASE / "artifacts", version="v2")
    P = pred.predict(X2)
    occ_now = d2.set_index("date")["Occupancy"].reindex(y2["date"]).fillna(0).astype(int).to_numpy()
    sensors = X2[["Temperature", "Humidity", "Light", "CO2", "HumidityRatio"]]
    comp = compare(y2["date"], sensors, occ_now, P, ControlConfig())
    comp["forecast_model_version"] = "v2"
    comp["replay"] = "Test Set 2 (datatest2.txt), 9,732 usable minutes; occupancy-at-t taken from the recorded label"
    (reports / "phase2_policy_comparison.json").write_text(json.dumps(comp, indent=2, default=str), encoding="utf-8")
    for dev in ("fan", "light"):
        print("\n==", dev)
        for r in comp[dev]:
            print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()})


if __name__ == "__main__":
    main()
