# Forecasting

## What is forecast

For each 15-minute block of the next day (96 blocks, issued at midnight), the gateway
forecasts the DT's **unmanaged net demand** (household demand minus rooftop PV) as
quantiles P10, P50 and P90. It then turns that into a **deficit forecast**: how much of
that demand is likely to be cut by a supply shortfall. The shortfall part uses the
statistical shortfall model (event rate rising with demand stress and cloudiness,
ESMI-based durations). The forecaster knows those rates but not the random draws, as a
day-ahead adequacy assessment would.

**Caveat: the deficit forecast is circular.** The shortfall rates it uses are the same
rates that generate the simulated shortfalls, so its calibration on simulated data is an
upper bound, not evidence of skill on a real feeder. The demand it forecasts is also
simulated (on real weather).

The forecast drives one operating decision: **how much community-battery energy to keep
in reserve for deficits** while the battery shaves the DT's evening peak (18:00–22:00)
on normal days.

## Models

| Model | Type |
|---|---|
| Seasonal naive | Yesterday's profile; P10/P90 from the last seven days at the same block |
| Weekly naive | Same weekday last week (point forecast) |
| XGBoost quantile | Gradient-boosted quantile regression on calendar, weather and lag features; retrained every 30 days on all earlier days, so test days are never in its training data |
| Chronos-2 | Amazon's time-series foundation model, zero-shot, with temperature and solar availability as covariates |

Everything runs on CPU. The UCI single-household XGBoost model in
`artifacts/models/real_xgboost_model.pkl` (trained by `train_real_model.py` on French
data) is kept only as the one-step forecaster of the legacy evening case and as a
methodology benchmark. It is a **proxy**: one French household is not an Indian
DT, so its accuracy says nothing about Indian demand. Running `python ai_forecasting/train_real_model.py` can also regenerate optional enhanced XGBoost, HistGradientBoosting and conformal-quantile artefacts locally; they are omitted from the submitted bundle and the annual simulation and dashboard do not load them.

## Accuracy (rolling origin)

<!-- results:forecast_accuracy:start -->
*Forecasts of SIMULATED DT demand on REAL weather (see ai_forecasting/README.md). Day-ahead, 96 blocks, issued at midnight; test days 28–364 of seed 0. MASE below 1 beats yesterday's profile. Chronos: amazon/chronos-2 (zero-shot): seed-0 demand forecasts reused from the committed run (seed-0 inputs are unchanged); Chronos was not re-run, so it is not in the decision-value runs.*

- The demand series is simulated by the household model, not metered Indian data.
- The deficit forecast samples the same statistical shortfall model that generates the simulated shortfalls (it knows the true event rates, not the draws), so its calibration is circular: it shows the decision logic works, not that real shortfalls are forecastable.
- The one-step XGBoost model in artifacts/models/ (legacy evening case) is trained on one French household (UCI dataset): a methodology proxy, not an Indian-trained forecaster.

**Peri-urban low-income DT**

| Model | MASE | MAE (kW) | Pinball loss (kW) | P10–P90 coverage |
|---|---:|---:|---:|---:|
| Seasonal naive | 1.02 | 1.2 | 0.48 | 53% |
| Weekly naive | 1.91 | 2.2 | 1.11 | – |
| XGBoost quantile | 1.54 | 1.8 | 0.65 | 68% |
| Chronos-2 (zero-shot) | 0.99 | 1.2 | 0.42 | 68% |

| Evening deficit-energy forecast from | P10–P90 coverage | Days above P90 | Mean P90 (kWh) | Mean realised (kWh) |
|---|---:|---:|---:|---:|
| Seasonal naive | 88% | 12% | 75.4 | 26.5 |
| XGBoost quantile | 88% | 12% | 63.8 | 26.5 |
| Chronos-2 (zero-shot) | 88% | 12% | 71.3 | 26.5 |

**Mixed urban DT**

| Model | MASE | MAE (kW) | Pinball loss (kW) | P10–P90 coverage |
|---|---:|---:|---:|---:|
| Seasonal naive | 1.01 | 1.6 | 0.60 | 53% |
| Weekly naive | 1.60 | 2.5 | 1.26 | – |
| XGBoost quantile | 1.37 | 2.2 | 0.74 | 68% |
| Chronos-2 (zero-shot) | 0.83 | 1.3 | 0.45 | 69% |

| Evening deficit-energy forecast from | P10–P90 coverage | Days above P90 | Mean P90 (kWh) | Mean realised (kWh) |
|---|---:|---:|---:|---:|
| Seasonal naive | 92% | 8% | 4.2 | 6.9 |
| XGBoost quantile | 92% | 8% | 2.4 | 6.9 |
| Chronos-2 (zero-shot) | 92% | 8% | 2.8 | 6.9 |
<!-- results:forecast_accuracy:end -->

## Decision value

<!-- results:forecast_decision:start -->
*SIMULATED. Year-long SAANJH runs, mean of 5 seeds. The community battery shaves the 18:00–22:00 peak but keeps a deficit reserve set by each policy.*

| Reserve policy | Peri-urban low-income DT: availability / outage h / peak shaved (MWh) | Mixed urban DT: availability / outage h / peak shaved (MWh) |
|---|---:|---:|
| full reserve (no peak shaving) | 54.1% / 186.0 h / 0.0 | 60.0% / 43.3 h / 0.0 |
| fixed 25% reserve (no forecast) | 52.3% / 192.9 h / 17.1 | 58.8% / 44.3 h / 18.6 |
| fixed 50% reserve (no forecast) | 53.6% / 188.2 h / 10.6 | 59.8% / 43.5 h / 11.7 |
| fixed 75% reserve (no forecast) | 54.0% / 186.5 h / 4.3 | 60.0% / 43.3 h / 4.7 |
| Seasonal naive P90 reserve | 54.1% / 186.0 h / 1.6 | 58.0% / 45.2 h / 19.8 |
| Seasonal naive P97 reserve | 54.1% / 186.0 h / 0.0 | 60.0% / 43.3 h / 4.2 |
| Seasonal naive P99.5 reserve | 54.1% / 186.0 h / 0.0 | 60.0% / 43.3 h / 0.1 |
| XGBoost quantile P90 reserve | 54.1% / 186.3 h / 3.0 | 57.7% / 45.5 h / 21.0 |
| XGBoost quantile P97 reserve | 54.1% / 186.0 h / 0.0 | 59.6% / 43.6 h / 6.1 |
| XGBoost quantile P99.5 reserve | 54.1% / 186.0 h / 0.0 | 60.0% / 43.3 h / 0.2 |
<!-- results:forecast_decision:end -->

## Limitations

- The demand series is simulated from the calibrated household model, not metered DT
  data. Real DT meter data would be noisier.
- Observed weather (NASA POWER) stands in for a day-ahead weather forecast, which
  flatters every model that uses weather covariates equally.
- The shortfall model is the same one that generates shortfalls in the simulation, so
  the deficit forecast is well specified by construction. A real SLDC adequacy forecast
  would be less well matched.

- Chronos-2 forecasts are reused from the committed seed-0 run (the seed-0 inputs did not
  change). Chronos was not re-run, so it is not in the decision-value runs.
- Features use the real calendar (weekday and month of each forecast day).

Run: `python ai_forecasting/evaluate.py --no-chronos` with the base requirements. With
Chronos-2, first `pip install -r requirements-forecast.txt` (it pulls in PyTorch, about
1 GB), then `python ai_forecasting/evaluate.py` (about 25 minutes on CPU). Chronos is
Apache-2.0 licensed; see [`docs/OPEN_SOURCE_NOTICES.md`](../docs/OPEN_SOURCE_NOTICES.md).
