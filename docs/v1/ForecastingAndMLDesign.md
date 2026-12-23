# Forecasting and Machine-Learning Design

## 1. Purpose

The WGDSS model forecasts future system demand.

It does not forecast future Total Running Availability (TRA) as an
uncontrolled process.

Capacity risk uses current accepted TRA or an explicit capacity plan.

## 2. Current Design Summary

| Design item | Current implementation | Status |
| --- | --- | --- |
| Target | Normalized demand proxy | Implemented; semantics require confirmation |
| Direct horizons | +1h through +6h | Implemented |
| Chronological holdout | Oldest 80 percent and newest 20 percent | Implemented |
| Walk-forward selection | Three expanding folds | Implemented |
| Baseline gate | 2 percent improvement on MAE and RMSE | Implemented; threshold requires governance |
| Frozen inference artifact | Estimator, transform, scaler, feature contract, and evidence | Implemented |
| Runtime retraining | Prohibited by design | Implemented inference path does not fit |
| Prediction intervals | Residual and empirical calibration | Implemented |
| Explainability | Importance, similar periods, factors, and quality | Implemented |
| Drift detection | No production monitor | Proposed |
| Formal model approval | No workflow | Proposed |

## 3. Forecast Target

The current target path is:

```text
PTL132 GENERATION TOTALS
    -> system_generation_total_mw
    -> current_demand_mw
    -> target_demand_mw
```

The source tag name contains `GENERATION TOTALS`.

The project currently uses it as a demand proxy.

T&TEC must confirm the semantic definition and unit.

## 4. Forecast Horizons

The direct fitted artifact contains:

- +1 hour.
- +2 hours.
- +3 hours.
- +4 hours.
- +5 hours.
- +6 hours.

The dashboard can also show:

- 30-minute estimate.
- 60-minute estimate.
- Full-day operational profile.

The direct artifact does not contain a separate +30-minute estimator.

Compatibility services can derive short-window and full-day values.

Label these values by method.

Do not describe every dashboard point as a direct fitted-model output.

## 5. Feature Contract

The base feature order is fixed in `FEATURE_COLUMNS`.

The full vector also includes engineered, calendar, interaction, and
missing-value features.

The artifact loader rejects a different order or length.

### 5.1 Demand history

Current features include:

- Current demand.
- Demand lag at 1, 2, 3, 6, 24, 48, and 168 hours.
- Target-time demand lag at 24, 48, and 168 hours.
- Rolling demand at 3, 6, 12, 24, and 168 hours.
- Same-hour seven-day averages.
- Demand volatility over six hours.
- Demand rate over 1, 3, and 6 hours.
- Difference from same-hour history.
- Difference from rolling history.

### 5.2 Time features

Current features include:

- Target hour cycle.
- Target day cycle.
- Month cycle.
- Day-of-year cycle.
- Weekday.
- Weekend.
- Public holiday.
- Wet season.
- Dry season.
- Day-type and hour interactions.

Calendar rules come from deterministic code and configuration.

### 5.3 Weather features

Current observed weather features include:

- Temperature.
- SCADA temperature.
- One-hour temperature lag.
- Three-hour rolling temperature.
- One-hour temperature rate.
- Humidity.
- Rainfall.
- Cloud cover.
- Wind speed.
- Pressure.

Current target-horizon weather features include:

- Forecast temperature.
- Forecast humidity.
- Forecast rainfall.
- Forecast cloud cover.
- Forecast wind speed.
- Forecast precipitation probability.

The training row stores the forecast weather source and issue time.

Forecast weather must be issued at or before the model issue time.

### 5.4 Grid-state features

Current issue-time features include:

- Corrected System Spin.
- Total Available (TA).
- Total Running Availability (TRA).
- Reserve-margin analytical field.
- Online-spare analytical field.
- One-hour grid-state lags.
- One-hour grid-state rates.
- Capacity-to-demand ratios.

These fields are context for demand forecasting.

Future observed TA, TRA, or spin must not enter a feature row.

The model target remains demand.

### 5.5 Engineered weather and load features

The model vector includes:

- Cooling-degree terms.
- Heating-degree terms.
- Target-hour temperature normals.
- Temperature difference from normal.
- Cooling and humidity interaction.
- Cooling and demand interaction.
- Temperature and demand-rate interaction.
- Forecast-to-current weather differences.
- Rainfall logarithms.
- Rain-probability ratio.
- Pressure difference.

These features are model inputs.

They do not prove a causal relationship.

## 6. Missing-Data Handling

The current transform:

1. Fits one fill value for each base feature from the training rows.
2. Uses the arithmetic mean when accepted training values exist.
3. Uses a configured code default when no training value exists.
4. Adds one missing indicator for each base feature.
5. Clips supported features at training-only 0.5 and 99.5 percentiles.
6. Records missing-input and clipped-input diagnostics.

The transform is fit separately inside each chronological fold.

Runtime inference reuses the frozen transform.

Runtime inference does not recompute fill values or clipping bounds.

Degraded input can increase uncertainty and apply an input-quality guard.

## 7. Fitted Preprocessing

The fitted state includes:

- Feature fill values.
- Lower clipping bounds.
- Upper clipping bounds.
- Temperature profile.
- Ridge `StandardScaler` when applicable.
- Exact feature names.
- Exact feature-vector length.

Tree candidates do not use a scaler.

No fitted categorical encoder exists.

Calendar categories are encoded by deterministic numeric features.

## 8. Baseline Models

The current baselines are:

- Persistence.
- Trend-adjusted persistence.
- Rolling trend.
- Same hour yesterday.
- Seasonal naive weekly.
- Historical hourly average.
- Target same-hour seven-day average.
- Similar periods.

The selected baseline can differ by horizon.

The service applies a past-only median residual correction.

## 9. Candidate Models

The current candidates are:

| Candidate | Family | Current status |
| --- | --- | --- |
| Ridge | Linear regularized regression | Implemented |
| Load-state residual Ridge | Linear residual model around a demand anchor | Implemented |
| `HistGradientBoostingRegressor` | Gradient-boosted trees | Implemented |
| Load-state residual histogram gradient boosting | Residual tree model | Implemented |
| `RandomForestRegressor` | Random forest | Implemented |
| `ExtraTreesRegressor` | Extremely randomized trees | Implemented |
| Similar-period blend | Candidate plus historical analog forecast | Implemented |

The repository does not contain XGBoost.

## 10. Training and Selection

For each horizon, the service:

1. Orders rows by feature time.
2. Excludes degraded, bad, and inactive source classes.
3. Uses the oldest 80 percent as the development period.
4. Uses the newest 20 percent as the holdout.
5. Creates three expanding walk-forward folds in development data.
6. Fits preprocessing on each fold training set.
7. Fits each candidate.
8. Tests similarity weights of 0, 0.25, 0.5, and 0.75.
9. Selects the lowest walk-forward MAE.
10. Uses RMSE, MAPE, and candidate identifier as tie breakers.
11. Applies a validation-only median residual correction.
12. Tests the candidate on the chronological holdout.
13. Activates the candidate only when it beats the baseline gate.

Training sample weights combine:

- Recency.
- Source quality.

The current recency half-life is 14 days.

This value is a code constant.

## 11. Validation

### 11.1 Current metrics

The current code calculates:

- MAE.
- RMSE.
- MAPE with zero-value exclusion.
- Residual standard deviation.
- Peak-demand error.
- Prediction interval coverage.
- Baseline comparison.

Metrics are stored by forecast horizon.

### 11.2 Required additions

Production validation should also calculate:

- WAPE with a zero-denominator safeguard.
- Error by hour.
- Error by temperature band.
- Error by rainfall band.
- Error by demand-ramp band.
- Peak-time error.
- Bias by horizon.
- Prediction interval coverage by horizon and regime.

These additions are proposed.

## 12. Baseline Gate

The current candidate gate is:

```text
candidate_MAE < baseline_MAE * 0.98
```

and:

```text
candidate_RMSE < baseline_RMSE * 0.98
```

Both conditions must pass.

When the gate fails, the selected baseline remains active.

The 2 percent value requires model-governance approval.

## 13. Prediction Uncertainty

The point forecast has one uncertainty value for each horizon.

The current uncertainty uses the maximum of:

- Residual standard deviation.
- MAE.
- Half RMSE.
- Empirical 90th-percentile absolute-error equivalent.
- 1.5 percent of forecast demand.
- Horizon-scaled 5 MW floor.
- Absolute 5 MW floor.

The current prediction interval level is 80 percent.

The service combines:

- Empirical residual quantiles.
- A minimum symmetric interval width.

The artifact stores residual uncertainty by horizon.

The risk engine uses this value as forecast sigma.

The normal risk approximation requires calibration review.

## 14. Explainability

The API can return:

- Active model.
- Selected baseline.
- Candidate evidence.
- Feature importance.
- Similar historical periods.
- Temperature/load correlation.
- Weather contribution.
- Demand-state contribution.
- Contributing factors.
- Data-quality warnings.
- Fallback reason.

Permutation importance is used when supported.

Explainability describes model evidence.

It does not prove causation.

## 15. Leakage Controls

The implemented controls include:

- Timestamp-only joins.
- Interval `available_at` checks.
- Target time after feature time.
- Forecast weather issued by the as-of cutoff.
- Training end before June.
- No June rows in preprocessing or model fitting.
- Training-only transform fitting.
- Exact frozen feature order.
- No runtime fit.
- Past-only similar periods.
- Past-only weather fallback.
- Exact replay cursor cohorts.
- Hidden holdout values in SCADA Test.
- No future observed TRA in no-action risk.

The integrity audit must run before release.

## 16. Training-Serving Skew

Training-serving skew occurs when training and runtime build different inputs.

Current controls include:

- One canonical `ForecastTrainingRow` schema.
- Shared `_feature_vector` code.
- Frozen fill values.
- Frozen clipping bounds.
- Frozen scaler.
- Frozen calendar configuration.
- Feature-order validation.
- Artifact schema validation.

Remaining gaps:

- No formal online/offline feature parity report.
- No feature-store version.
- No code commit in the artifact.
- No dependency manifest in the artifact.

## 17. Live Inference

The current runtime:

1. Builds cutoff-safe inference rows.
2. Loads the configured artifact.
3. Checks the hash when a hash is configured.
4. Checks schema, version, feature order, and horizon set.
5. Applies frozen preprocessing.
6. calls `predict`.
7. Applies the stored bias.
8. Applies the stored similar-period weight.
9. returns demand and uncertainty.

The runtime does not train the model.

## 18. Drift Detection

A production drift service should compare:

- Feature distributions.
- Missing rates.
- Clipping rates.
- Demand error.
- Residual bias.
- Prediction interval coverage.
- Error by hour.
- Error by weather band.
- Active baseline performance.

The current dashboard exposes some model evidence.

It does not implement automated drift detection.

No drift threshold is approved.

## 19. Retraining Triggers

Proposed triggers include:

- Approved new historical data.
- Sustained error above an approved limit.
- Sustained interval undercoverage.
- Material input drift.
- Changed source semantics.
- Changed unit or quality mapping.
- Changed calendar policy.
- Changed feature contract.
- Scheduled governance review.

Retraining must not start automatically from a runtime API request.

Additional data does not guarantee better accuracy.

Every candidate must pass the baseline and integrity gates.

## 20. Deployment and Rollback

Deployment must use the complete frozen package.

The loader must reject:

- Hash mismatch.
- Unsupported schema.
- Wrong model version.
- Wrong feature profile.
- Wrong feature order.
- Wrong vector length.
- Missing horizon.
- Missing fitted transform.
- Invalid uncertainty.
- Failed baseline evidence.
- Training after the approved cutoff.

Rollback restores the prior approved artifact, hash, code, and dependencies.

See [HistoricalDataAndMLGuide.md](HistoricalDataAndMLGuide.md).

## 21. Current Gaps

| Gap | Effect | Priority |
| --- | --- | --- |
| Demand source semantics are not approved | Target meaning can be wrong | Critical |
| Engineering units are not approved | Features and target can be scaled incorrectly | Critical |
| Formal dataset version is missing | Reproduction requires several separate hashes | High |
| Code version is absent from artifact | Release reconstruction is incomplete | High |
| Dependency manifest is absent from artifact | Runtime compatibility can change | High |
| WAPE is not calculated | Aggregate percentage error is missing | Medium |
| Hour and temperature error slices are missing | Regime weakness is harder to detect | High |
| No drift monitor | Degradation is not detected automatically | High |
| No formal approval workflow | A technical export is not an approved release | Critical |
| No model registry | Promotion and rollback are manual | Medium |
| No production accuracy acceptance limits | Release gate is incomplete | Critical |
