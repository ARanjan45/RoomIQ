# RoomIQ - Phase 2 Model Improvements

Selection (Ridge alpha, occupancy threshold) uses the validation split only. Test Set 1 / Test Set 2 are never used for selection.

## Temperature forecast (10 min, MAE / RMSE in C)

| Split | Persistence | Phase-1 RF | Phase-2 trend-delta | Beats persistence? |
|---|---|---|---|---|
| val | 0.0510 / 0.0777 | 0.0862 / 0.1066 | **0.0466** / 0.0651 | yes |
| test1 | 0.0569 / 0.0951 | 0.1173 / 0.2130 | **0.0476** / 0.0718 | yes |
| test2 | 0.0552 / 0.0871 | 0.1222 / 0.2411 | **0.0537** / 0.0781 | yes |

Selected Ridge alpha (validation): 1.0

## Humidity forecast (10 min, MAE / RMSE in %)

| Split | Persistence | Phase-1 RF | Phase-2 trend-delta | Beats persistence? |
|---|---|---|---|---|
| val | 0.1745 / 0.2690 | 3.0987 / 3.8122 | **0.1203** / 0.1903 | yes |
| test1 | 0.1562 / 0.2412 | 0.2793 / 0.4153 | **0.1215** / 0.2022 | yes |
| test2 | 0.1747 / 0.2562 | 1.5714 / 2.4478 | **0.1715** / 0.2697 | yes |

Selected Ridge alpha (validation): 1.0

## Honest reading

- Phase-1 Random Forest on absolute targets loses to persistence everywhere (it cannot extrapolate).
- Phase-2 trend-delta beats persistence on MAE in every split, but the margins on Test Set 2 are small (temperature ~3%, humidity ~2%).
- Splits where Phase-2 is WORSE than persistence on RMSE: humidity test2.
- Occupancy gains come from the learner + validation-tuned threshold; Test Set 1 precedes training in time, so only Test Set 2 is a strictly forward-in-time evaluation.

## Occupancy (t+10 min)

Decision threshold tuned on validation: **0.82**

| Split | Model | Precision | Recall | F1 | Accuracy |
|---|---|---|---|---|---|
| val | Phase-1 RF | 0.9806 | 0.9439 | 0.9619 | 0.9729 |
| val | Phase-2 HistGB | 0.9777 | 0.9694 | 0.9735 | 0.9809 |
| test1 | Phase-1 RF | 0.9181 | 0.5536 | 0.6907 | 0.8216 |
| test1 | Phase-2 HistGB | 0.9498 | 0.8739 | 0.9103 | 0.9380 |
| test2 | Phase-1 RF | 0.9781 | 0.7693 | 0.8612 | 0.9483 |
| test2 | Phase-2 HistGB | 0.9723 | 0.8492 | 0.9066 | 0.9635 |

Note: all features are past/current only (unchanged from Phase-1). The improvement is in the learner and threshold, not in extra information.
