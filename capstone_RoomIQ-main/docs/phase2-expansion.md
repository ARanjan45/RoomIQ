# RoomIQ - Phase 2 expansion (DSN4092)

Additive changes on top of the submitted Phase-1 system. Phase-1 behaviour is unchanged unless you opt in.

## Run order (from `ml/`)
```powershell
python run_preprocessing.py     # Phase-1
python run_training.py          # Phase-1 models (needed as comparison + artifacts)
python run_phase2_models.py     # improved models  -> artifacts/*_v2.joblib, reports/phase2_model_comparison.{md,json}
python run_phase2_analysis.py   # anomalies + policy comparison -> reports/phase2_*.json
pytest tests -v                 # 70 tests
$env:ROOMIQ_MODEL_VERSION="v2"  # optional: serve v2 models from the API / replay (default v1)
python run_api.py
```
Frontend: new page `/phase2` ("Phase 2 Lab"), reads `/api/phase2/*`.

## What was added
| Item | Where |
|---|---|
| Delta-target trend models (temp/humidity) + HistGB occupancy with validation-tuned threshold | `src/models/improved.py`, `run_phase2_models.py` |
| Sensor-jump anomaly detector (+ synthetic injection test) | `src/analysis/anomaly.py` |
| Fan/light policy comparison + assumption-based energy proxy | `src/analysis/policy_comparison.py` |
| Report endpoints (404 with explicit message if not generated) | `src/api/routes/phase2.py` |
| Opt-in model switch | `ROOMIQ_MODEL_VERSION=v2` (config -> manager -> simulator -> predictor) |
| Tests | `tests/test_phase2.py` |
| 2D Room Digital Twin on `/simulation` (virtual fan/light, forecast occupancy, dataset channels, decision pipeline from real transition events) | `frontend/src/components/simulation/RoomTwin.tsx` |
| One type fix | `latest_record?` on `SimulationStateSummary` (live-room page failed `tsc`) |

## Results (all from the real run; see reports/phase2_model_comparison.md)
- Occupancy F1: Test 1 0.691 -> 0.910, Test 2 0.861 -> 0.907 (same features; learner + threshold changed).
- Temperature MAE Test 2: persistence 0.0552, Phase-1 RF 0.1222, Phase-2 0.0537.
- Humidity MAE Test 2: persistence 0.1747, Phase-1 RF 1.5714, Phase-2 0.1715 (RMSE is slightly worse than persistence on Test 2).
- Anomaly detector: Isolation Forest was tried and rejected (12-22% recall on synthetic spikes). Jump detector flags 0.26% of training minutes, 0.15% Test 1, 4.57% Test 2 (genuine volatility shift in Test 2).
- Policy comparison: single-threshold fan switches 12 times (shortest gap 1 min) vs 6 for RoomIQ (262 min). Light rule at the default 250 lux leaves 1,956 occupied minutes unlit; 600 lux cuts that to 322.

## Not claimed
No measured energy savings (proxy = ON-minutes x assumed wattage). Anomaly flags are unsupervised and unlabelled.
Light readings in this dataset largely reflect the room's own lamps, so lux-gated light control is circular here.

## Digital twin notes
Ported from the Phase-1 hardware UI but kept honest: sensor nodes are labelled as dataset channels (not PIR/DHT11), occupancy is the
t+10 min *forecast*, fan/light are *virtual*, and the Requested -> Accepted -> Applied pipeline is drawn from real `/api/events`
entries (all three stages share one simulated timestamp; it is not a hardware acknowledgement). During continuous replay device
states update live; the sensor readings shown come from the last manually stepped row (labelled).
