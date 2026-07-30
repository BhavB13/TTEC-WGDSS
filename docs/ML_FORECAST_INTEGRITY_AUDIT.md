# ML Forecast Integrity Audit

## Purpose

This audit answers whether the WGDSS demand line is a genuine as-of forecast
or a copy of later June demand.

The answer is:

- the frozen direct 1h-through-6h forecasts are genuine predictions;
- June actual demand is not present in the model artifact or feature vector;
- the prior chart presentation overstated apparent accuracy by drawing
  retrospectively calculated profile values over already observed hours.

The chart displays actual demand before the present boundary, a rolling
previous-hour forecast for elapsed intervals, and the cyan forward forecast
from the latest observed value onward.

For an elapsed target hour `t`, the comparison line uses the frozen model's
`+1h` prediction built at `t-1`. If an issued cohort was persisted, the stored
value is used. Otherwise WGDSS deterministically reconstructs that issue using
only features available at `t-1` and labels its provenance accordingly. It
never substitutes the retrospective full-day profile for this accuracy line.
The UI reports elapsed `+1h` MAE and exposes forecast issue time, error, and
stored-versus-reconstructed provenance in the tooltip.

## Forecast Paths

WGDSS contains two related but different paths:

1. **Frozen direct-horizon model**
   - Issues independent +1h through +6h forecasts.
   - Uses the reviewed `demand-forecast-v5.0` artifact.
   - Estimator, preprocessing, feature order, and calibration are frozen.
   - Training data ends on 2026-05-31.
   - June is used only for simulated-live inference and later scoring.

2. **Full-day replay profile**
   - Supplies the remainder of the day for chart context.
   - Uses hourly history, recent load-state residuals, and recursive future
     predictions.
   - In SCADA replay mode it is explicitly statistical and cannot fit on June.
   - In synthetic demonstration mode it can validate a small model against
     deterministic synthetic history; that accuracy is not production evidence.

The direct frozen points replace the corresponding +1h-through-6h portion of
the full-day profile when a complete exact-cursor cohort is available.

TRA is not a demand-model target. Missing or hidden TRA can make capacity risk
unavailable or wrong, but it cannot by itself make the demand forecast copy
future demand. TRA is held as operator-controlled capacity when evaluating
generation need.

## Replay Test Window

The imported archive contains demand, temperature, and corrected spin through
June 30, but full TA/TRA capacity evidence ends on June 26. WGDSS now derives
the test window from quality-accepted five-tag snapshots:

- source window: 2026-06-03 00:00 through 2026-06-26 23:00;
- selectable complete days: 21;
- incomplete days excluded from as-of selection: June 11, 16, and 21;
- demand-only/three-tag days excluded: June 27 through June 30.

Selecting a complete date seeks the replay to midnight and pauses it. The same
frozen forecast and capacity-risk path used for the latest replay interval then
runs with only features available at that selected cursor. Play and Step
continue from there; Sync Now returns to the latest usable SCADA interval.

## Leakage Controls

- Configured training period: 2025-10-01 through 2026-05-31.
- Configured simulated-live period: 2026-06-01 through 2026-06-30.
- Feature and target timestamps must both fall in the training period before a
  row can enter an artifact.
- Snapshot observation time, availability time, model issue time, and target
  time are stored separately.
- Demand lags, rolling means, target-hour historical values, and weather are
  included only when available by the issue time.
- Forecast weather revisions with a later issuance time are rejected.
- Scaling, clipping, missing-value fill, model selection, and fitting are
  completed before June inference.
- Runtime frozen inference calls `predict` only.
- Elapsed replay accuracy uses a rolling `t-1` issue boundary for each target
  hour and batches those immutable as-of rows without fitting or preprocessing
  mutation.
- The API reports model training cutoff separately from forecast issue time;
  selecting a June issue date does not relabel June as model training.
- `target_demand_mw` is not a model feature.
- Altering future snapshots by 5,000 MW does not change an earlier as-of
  feature fingerprint.
- Altering the inference row's target demand by 5,000 MW does not change its
  prediction.

## June Out-of-Sample Result

The read-only audit sampled 181 issue times at three-hour intervals from
2026-06-04 00:00 through 2026-06-26 12:00. Each issue rebuilt features using
only data available at that time and was scored later against the target
snapshot.

| Horizon | Forecasts | Frozen model MAE | Frozen model RMSE | Persistence MAE | Same-hour-yesterday MAE | Exact matches |
|---|---:|---:|---:|---:|---:|---:|
| +1h | 181 | 17.49 MW | 25.23 MW | 79.52 MW | 52.45 MW | 0 |
| +2h | 181 | 22.11 MW | 30.68 MW | 102.67 MW | 49.34 MW | 0 |
| +3h | 181 | 23.79 MW | 32.80 MW | 113.70 MW | 51.30 MW | 0 |
| +4h | 181 | 25.05 MW | 34.30 MW | 122.30 MW | 52.34 MW | 0 |
| +5h | 181 | 25.77 MW | 34.43 MW | 135.62 MW | 49.41 MW | 0 |
| +6h | 181 | 26.37 MW | 35.65 MW | 150.60 MW | 51.39 MW | 0 |

An exact match means an absolute difference below 0.01 MW. There were no exact
matches across 1,086 scored forecasts.

## Why Accuracy Improved

The improvement is mainly explained by:

- corrected irregular-interval timestamp alignment;
- separate source-regime handling instead of mixing SCADA and synthetic rows;
- target-hour demand lags and same-hour historical context;
- rolling 3h/6h/12h/24h/168h demand state;
- load-rate and volatility features;
- weather and forecast-weather context;
- direct models fitted separately for each horizon;
- chronological model selection and fallback to a stronger baseline when ML
  does not win.

Electric demand also follows a strong daily shape, so a model with recent load
state and target-hour history can be substantially more accurate than plain
persistence.

## Reproduce

From `backend`:

```powershell
venv\Scripts\python.exe scripts\audit_frozen_forecast_integrity.py
```

For a faster spot check:

```powershell
venv\Scripts\python.exe scripts\audit_frozen_forecast_integrity.py `
  --stride-hours 12
```

The command is read-only. It reports artifact provenance, baseline
comparisons, exact-copy counts, and the target-value blindness check.

## Limitations

- June is only one month and is not enough for production approval.
- Synthetic replay accuracy is deliberately easy and must not be quoted as
  evidence of utility performance.
- Archived provider-issued weather forecasts are incomplete; past-only weather
  baselines are labelled as degraded where used.
- The displayed validation MAE is historical validation evidence, not a claim
  that each active forecast will have that error.
- Seasonal changes, outages, holidays, industrial events, and future dispatch
  regimes require substantially more untouched data.
