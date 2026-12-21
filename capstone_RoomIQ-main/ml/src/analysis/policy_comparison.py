"""Policy comparison + ASSUMPTION-BASED energy proxy for RoomIQ (simulation only).

All numbers come from replaying recorded rows. Energy figures are PROXIES computed as
on-minutes x an assumed rated power; the dataset contains no energy measurements, so
nothing here is a measured saving.
"""
from datetime import datetime
from typing import Dict, List
import numpy as np
import pandas as pd

from src.control.models import ApplianceState, ControlConfig, PredictionPayload, SensorSnapshot
from src.control.policy import RoomIQControlPolicy

STEP_MIN = 1.0


def _switches(series: np.ndarray) -> int:
    return int((np.diff(series.astype(int)) != 0).sum())


def _shortest_gap_min(series: np.ndarray) -> float:
    idx = np.where(np.diff(series.astype(int)) != 0)[0]
    return float(np.diff(idx).min() * STEP_MIN) if len(idx) > 1 else float("nan")


def run_roomiq_policy(dates, sensors: pd.DataFrame, preds: Dict, cfg: ControlConfig):
    pol, st = RoomIQControlPolicy(cfg), ApplianceState()
    fan, light = [], []
    for i in range(len(sensors)):
        snap = SensorSnapshot(
            timestamp=pd.Timestamp(dates.iloc[i]).to_pydatetime(),
            temperature=float(sensors["Temperature"].iloc[i]), humidity=float(sensors["Humidity"].iloc[i]),
            light=float(sensors["Light"].iloc[i]), co2=float(sensors["CO2"].iloc[i]),
            humidity_ratio=float(sensors["HumidityRatio"].iloc[i]))
        p = PredictionPayload(
            forecast_temperature=float(preds["future_temperature"][i]),
            forecast_humidity=float(preds["future_humidity"][i]),
            predicted_occupancy=int(preds["future_occupancy"][i]),
            occupancy_probability=float(preds["occupancy_probability"][i]))
        out = pol.step(snap, p, st)
        st = out.new_state
        fan.append(st.fan_on); light.append(st.light_on)
    return np.array(fan), np.array(light)


def summarise(name, on: np.ndarray, watts: float, occ_now: np.ndarray, extra=None) -> Dict:
    minutes = float(on.sum() * STEP_MIN)
    d = {"strategy": name, "on_minutes": minutes, "on_percent": float(on.mean() * 100),
         "switches": _switches(on), "shortest_gap_minutes": _shortest_gap_min(on),
         "energy_proxy_kwh": minutes / 60.0 * watts / 1000.0}
    if occ_now is not None:
        d["on_while_vacant_minutes"] = float((on & (occ_now == 0)).sum() * STEP_MIN)
        d["occupied_while_off_minutes"] = float((~on & (occ_now == 1)).sum() * STEP_MIN)
    if extra:
        d.update(extra)
    return d


def compare(dates, sensors, occ_now, preds, cfg: ControlConfig, light_w=40.0, fan_w=60.0,
            lux_sweep=(250.0, 400.0, 600.0, 1000.0)) -> Dict:
    n = len(sensors)
    temp_now = sensors["Temperature"].to_numpy()
    res: Dict = {"assumptions": {"light_rated_watts": light_w, "fan_rated_watts": fan_w,
                                 "config": cfg.model_dump(), "rows": n,
                                 "note": "Energy is on-minutes x ASSUMED wattage. Not measured."}}

    fan, _ = run_roomiq_policy(dates, sensors, preds, cfg)
    reactive = temp_now >= cfg.fan_temp_on_threshold   # single threshold, no forecast / hysteresis
    hot_uncovered = lambda on: float(((temp_now >= cfg.fan_temp_on_threshold) & ~on).sum() * STEP_MIN)
    res["fan"] = [
        summarise("always_on", np.ones(n, bool), fan_w, occ_now, {"hot_but_fan_off_minutes": 0.0}),
        summarise("reactive_single_threshold (current temp, no hysteresis)", reactive, fan_w, occ_now,
                  {"hot_but_fan_off_minutes": hot_uncovered(reactive)}),
        summarise("roomiq (forecast + hysteresis + min interval)", fan, fan_w, occ_now,
                  {"hot_but_fan_off_minutes": hot_uncovered(fan)}),
    ]

    light_rows: List[Dict] = [
        summarise("always_on", np.ones(n, bool), light_w, occ_now),
        summarise("oracle_true_occupancy (upper bound; uses ground truth)", occ_now == 1, light_w, occ_now),
    ]
    for lux in lux_sweep:
        c2 = cfg.model_copy(update={"light_lux_threshold": lux})
        _, light = run_roomiq_policy(dates, sensors, preds, c2)
        light_rows.append(summarise(f"roomiq (lux threshold {lux:.0f})", light, light_w, occ_now))
    res["light"] = light_rows
    res["caveat"] = ("In UCI data the Light sensor reading largely reflects the room's own lamps being on "
                     "when people are present, so a lux-gated rule rarely triggers; the lux sweep exposes this.")
    return res
