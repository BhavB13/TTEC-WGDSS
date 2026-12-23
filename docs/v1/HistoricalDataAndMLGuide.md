# Historical Data and Machine-Learning Guide

## 1. Purpose

This guide defines the controlled historical-data and model lifecycle for
WGDSS.

The live application must load an approved fitted model.

The live application must run inference only.

Model training must use a separate controlled process.

## 2. Current Status

| Function | Status | Repository location |
| --- | --- | --- |
| Historical SCADA file import | Implemented | `backend/app/services/historical_data_import_service.py` |
| Immutable raw SCADA storage | Implemented | `backend/app/models/scada.py` |
| Interval-aware hourly alignment | Implemented | `backend/app/services/scada_snapshot_service.py` |
| Forecast training-row build | Implemented | `backend/app/services/forecast_dataset_service.py` |
| Chronological model comparison | Implemented | `backend/app/services/demand_forecast_model_service.py` |
| Direct +1h through +6h models | Implemented | `backend/app/services/demand_forecast_model_service.py` |
| Frozen fitted artifact export | Implemented | `backend/app/services/frozen_model_artifact_service.py` |
| Frozen artifact inference | Implemented | `backend/app/services/frozen_snapshot_model_service.py` |
| Artifact hash verification | Implemented when configured | `FROZEN_DEMAND_MODEL_ARTIFACT_SHA256` |
| Supervised refresh | Implemented as a command path | `backend/app/services/forecast_refresh_service.py` |
| Formal model approval workflow | Proposed | Not implemented |
| Model registry | Proposed | Not implemented |
| Automated drift monitor | Proposed | Not implemented |
| Automated model rollback | Proposed | Not implemented |

The repository does not contain an XGBoost model.

## 3. Workflow Separation

Do not combine these workflows.

| Workflow | Input | Output | Runtime rule | Status |
| --- | --- | --- | --- | --- |
| Live inference | Quality-accepted as-of features and approved artifact | Demand forecast and uncertainty | Must not call `fit`, `partial_fit`, or `fit_transform` | Implemented |
| Historical backfill | Approved historical source files | Raw records, aligned snapshots, and provenance | Must not change an issued forecast | Implemented for files |
| Data correction | New source evidence or approved mapping correction | New audited dataset version | Must preserve original records | Partially implemented |
| Model training | Versioned training dataset | Candidate metrics and fitted candidates | Must run outside request handling | Implemented as supervised service and scripts |
| Model evaluation | Chronological validation and holdout rows | Metrics, baseline comparison, and uncertainty | Must not use future rows | Implemented |
| Model approval | Candidate package and review evidence | Approved or rejected release | Must use named approvers | Proposed |
| Model deployment | Approved artifact and hash | Runtime model release | Must not refit preprocessing | Partially implemented |
| Model rollback | Prior approved artifact and hash | Restored model release | Must preserve incident evidence | Manual procedure only |

## 4. Data Period Policy

The configured policy is:

| Period | Current dates | Use | Status |
| --- | --- | --- | --- |
| Training and validation | 2025-10-01 through 2026-05-31 | Fit, selection, and chronological validation | Implemented configuration |
| Simulated live | 2026-06-01 through 2026-06-30 | Frozen inference and replay | Demonstration or mock |

June must not enter:

- Fill-value fitting.
- Clipping-bound fitting.
- Scaling.
- Temperature-profile fitting.
- Feature selection.
- Candidate selection.
- Hyperparameter selection.
- Estimator fitting.
- Validation.
- Residual calibration.
- Baseline selection.

`DataPeriodPolicy` rejects an overlap between training and simulated-live
periods.

The artifact integrity audit also rejects a model trained after May 31, 2026.

## 5. Historical Backfill

### 5.1 Purpose

Historical backfill adds source records that were not available during the
original import.

It does not alter the source file.

### 5.2 Procedure

1. Obtain the approved source.
2. Make the source read-only.
3. Record the source owner.
4. Record the extraction date.
5. Record the requested time period.
6. Calculate the SHA-256 source hash.
7. Validate the source schema.
8. Validate units, timestamps, and raw quality.
9. Import the source into a non-production database.
10. Review duplicate and gap reports.
11. Build aligned hourly snapshots.
12. Compare aligned values with the source.
13. Assign a dataset version.
14. Run data-quality tests.
15. Obtain approval before the data enters a training dataset.

Use:

```powershell
cd backend
.\venv\Scripts\python.exe scripts\import_historical_dataset.py "<source>"
```

Use [SCADAIntegrationGuide.md](SCADAIntegrationGuide.md) for source validation.

## 6. Data Correction

### 6.1 Rule

Do not edit a raw record in place.

Preserve:

- Original file.
- Original hash.
- Original raw row.
- Original source time.
- Original quality.
- Original import run.

### 6.2 Procedure

1. Record the correction request.
2. Identify the affected source records.
3. Obtain corrected source evidence.
4. Import the correction as a new audited event.
5. Record the correction reason and approver.
6. Mark superseded derived records.
7. Rebuild affected hourly snapshots.
8. Rebuild affected forecast rows.
9. Compare old and new values.
10. Create a new dataset version.
11. Do not alter an already issued forecast.
12. Retrain only through the controlled model workflow.

The current schema preserves imports and hashes.

It does not implement a complete source-revision or dataset-release registry.

That function is proposed.

## 7. Versioned Dataset Procedure

The training dataset must record:

- Dataset identifier.
- Dataset version.
- Creation time.
- Source file hashes.
- Source labels.
- Source period.
- Mapping version.
- Unit-map version.
- Quality-policy version.
- Alignment method.
- Feature-code version.
- Included record count.
- Excluded record count.
- Duplicate count.
- Gap report.
- Correction history.
- Approval status.

The current artifact stores source hashes and source labels.

The current database stores import hashes and alignment evidence.

The current implementation does not create one formal dataset-version
identifier.

## 8. Training-Row Build

Build rows with:

```powershell
.\venv\Scripts\python.exe scripts\build_forecast_training_rows.py
```

The service builds direct horizons:

- +1 hour.
- +2 hours.
- +3 hours.
- +4 hours.
- +5 hours.
- +6 hours.

Each row must satisfy:

```text
feature_timestamp < target_timestamp
```

```text
feature_available_at <= forecast_issue_time
```

The target value must not appear in the feature vector.

The row key is unique for `feature_timestamp` and `horizon_hours`.

## 9. Model Training

### 9.1 Controlled command

Use:

```powershell
.\venv\Scripts\python.exe scripts\train_demand_forecast_model.py
```

Do not expose this command through a public runtime API.

### 9.2 Current candidates

The service compares:

- Persistence.
- Trend-adjusted persistence.
- Rolling trend.
- Same hour yesterday.
- Seasonal naive weekly.
- Historical hourly average.
- Target same-hour seven-day average.
- Similar periods.
- Ridge.
- Load-state residual Ridge.
- `HistGradientBoostingRegressor`.
- Load-state residual histogram gradient boosting.
- `RandomForestRegressor`.
- `ExtraTreesRegressor`.
- Candidate and similar-period blends.

### 9.3 Preprocessing

For each chronological training fold, the code fits:

- Per-feature fill values from the training rows.
- Training-only clipping bounds.
- A temperature profile.
- A `StandardScaler` for Ridge candidates.
- Missing-value indicator features.

Current fill values use the arithmetic mean of accepted training values.

They do not use the median.

Tree models do not use a fitted scaler.

Calendar features use deterministic code.

The current model does not use fitted categorical encoders.

## 10. Model Evaluation

### 10.1 Chronological structure

The current service:

1. Sorts rows by feature time.
2. Uses the oldest 80 percent for model development.
3. Uses the newest 20 percent as the holdout.
4. Uses three expanding walk-forward folds inside the development period.
5. Selects a baseline on past-only folds.
6. Selects a candidate on past-only folds.
7. Applies a validation-only median residual correction.
8. Evaluates the selected candidate on the newest holdout.
9. Keeps the baseline active when the candidate gate fails.

Do not shuffle rows.

Do not use a random split.

### 10.2 Current baseline gate

The candidate must improve both:

- Mean Absolute Error (MAE).
- Root Mean Squared Error (RMSE).

The current minimum improvement is 2 percent.

This value is a code constant.

It is not an approved operating policy.

### 10.3 Required metric set

| Metric | Purpose | Current status |
| --- | --- | --- |
| MAE | Average absolute MW error | Implemented |
| RMSE | Penalize larger MW errors | Implemented |
| Weighted Absolute Percentage Error (WAPE) | Portfolio-scale percentage error | Proposed |
| Mean Absolute Percentage Error (MAPE) | Average point percentage error | Implemented with zero-value exclusion |
| Peak-demand error | Difference between observed and predicted peaks | Implemented |
| Error by forecast horizon | Compare +1h through +6h | Implemented |
| Error by hour | Detect time-of-day weakness | Proposed |
| Error by temperature band | Detect weather-regime weakness | Proposed |
| Prediction interval coverage | Check uncertainty calibration | Implemented during evaluation |
| Improvement over baseline | Prove model value | Implemented for MAE and RMSE |

MAPE excludes rows where the actual value is zero.

WAPE should use:

```text
WAPE =
    sum(abs(actual - forecast))
    / sum(abs(actual))
    * 100
```

When the denominator is zero, report WAPE as unavailable.

### 10.4 Evaluation slices

Before production approval, report metrics by:

- Forecast horizon.
- Hour of day.
- Weekday and weekend.
- Wet and dry season.
- Temperature band.
- Rainfall band.
- Data-quality class.
- Demand-ramp class.
- Normal and peak-demand periods.

Only horizon-level metrics are complete in the current code.

## 11. Model Approval

Formal approval is not implemented.

A production approval package should contain:

1. Dataset version.
2. Source and correction report.
3. Feature contract.
4. Candidate list.
5. Hyperparameters.
6. Chronological split report.
7. Baseline comparison.
8. All required metrics.
9. Prediction interval coverage.
10. Leakage audit.
11. June or later out-of-sample results.
12. Known limitations.
13. Model artifact hash.
14. Code version.
15. Dependency lock.
16. Named reviewer.
17. Named approver.

Reject the model when:

- It does not beat the approved baseline.
- It fails a leakage check.
- A required unit is unconfirmed.
- The feature contract is incomplete.
- Prediction intervals are not credible.
- Peak-period performance is unsafe.

## 12. Required Model Package

The approved package must contain these items:

| Package item | Current implementation | Required action |
| --- | --- | --- |
| Trained estimator | Stored per horizon | Retain |
| Fitted preprocessing | Stored as `_FeatureTransform` | Retain and treat as immutable |
| Fitted scalers | Stored for Ridge candidates | Retain when applicable |
| Exact feature order | Stored as base and vector feature lists | Retain and validate at load |
| Fill values | Stored in fitted transform | Retain |
| Encoders | No fitted encoders are used | Record `not applicable` unless design changes |
| Training period | Stored and checked | Retain |
| Dataset version | Source hashes and labels only | Add formal dataset version |
| Model version | `demand-forecast-v5.0` | Retain and govern |
| Model hash | Calculated at export and optionally pinned | Make hash pin mandatory for production |
| Code version | Not stored in artifact | Add source-control commit identifier |
| Hyperparameters | Stored in selected candidate | Retain |
| Validation metrics | Stored per horizon | Expand metric slices |
| Baseline comparison | Stored per horizon | Retain |
| Residual uncertainty by horizon | Stored per horizon | Retain and calibrate |
| Known limitations | Kept in documentation | Add to release manifest |
| Dependency versions | Not stored in artifact | Add lock and package manifest |
| Approval record | Not stored | Add release approval record |

The current artifact schema is:

```text
wgdss-frozen-demand-model-v2
```

The current default artifact path is:

```text
backend/var/models/wgdss-demand-v5.joblib
```

The artifact is not tracked by Git.

## 13. Artifact Export

Use:

```powershell
.\venv\Scripts\python.exe scripts\export_frozen_demand_model.py `
  --output "var\models\wgdss-demand-v5.joblib"
```

The exporter requires validated +1h through +6h candidates.

It rejects a horizon that did not beat its selected baseline.

Record the returned SHA-256 hash.

Set:

```text
FROZEN_DEMAND_MODEL_ARTIFACT_SHA256=<APPROVED_SHA256>
```

The hash is optional in current development configuration.

It should be mandatory in production.

## 14. Model Deployment

### 14.1 Current deployment method

Deployment uses a configured local joblib file.

There is no model registry.

### 14.2 Controlled procedure

1. Stop the backend.
2. Back up the current approved artifact.
3. Verify the candidate package.
4. Verify the artifact SHA-256.
5. Verify the model and feature versions.
6. Verify all six horizon models.
7. Verify the training end date.
8. Copy the approved artifact to the release path.
9. Set the approved artifact hash.
10. Start the backend.
11. Check model status.
12. Run a known-input inference test.
13. Compare the result with the release report.
14. Record the deployment time and operator.

Do not fit any object during deployment.

## 15. Live Inference

The runtime sequence is:

1. Select the latest quality-accepted as-of boundary.
2. Build one feature row for each horizon.
3. Check feature and source availability times.
4. Verify the artifact hash when configured.
5. Verify the artifact schema and feature order.
6. Apply the frozen fill values and clipping bounds.
7. Apply the frozen scaler when present.
8. Run `predict`.
9. Apply the stored bias and similar-period blend.
10. Return demand and uncertainty.
11. Send the result to the risk engine.

The runtime must not call:

- `fit`.
- `partial_fit`.
- `fit_transform`.
- Model selection.
- Hyperparameter selection.

## 16. Monitoring

Monitor:

- Model version.
- Artifact hash.
- Feature-profile version.
- Input feature order.
- Missing-feature ratio.
- Clipped-input count.
- Source quality.
- Forecast availability.
- Error by horizon after actual values arrive.
- Bias.
- MAE and RMSE.
- WAPE when implemented.
- Peak-demand error.
- Prediction interval coverage.
- Drift by hour and weather band.

The current code returns model and quality evidence.

It does not implement a production drift-monitoring service.

## 17. Retraining Triggers

Retraining should require review when:

- A controlled data update is approved.
- Forecast error exceeds an approved limit.
- Prediction interval coverage leaves an approved range.
- Input distributions change materially.
- A source tag, unit, or quality map changes.
- A feature contract changes.
- Seasonal coverage improves.
- The approved schedule requires review.

No trigger value is approved.

More data does not guarantee better accuracy.

New data can add errors, bias, unit changes, duplicate records, and new
operating regimes.

The candidate must still beat the approved baseline.

## 18. Model Rollback

Keep:

- Prior approved artifact.
- Prior artifact hash.
- Prior model package.
- Prior code version.
- Prior dependency lock.
- Prior validation report.
- Prior approval record.

Rollback procedure:

1. Stop the backend.
2. Preserve logs and failed-release evidence.
3. Restore the prior approved artifact.
4. Restore the prior configured hash.
5. Restore compatible code and dependencies when required.
6. Start the backend.
7. Verify the model version and hash.
8. Run the known-input test.
9. Record the rollback.
10. Open a model incident review.

## 19. Integrity Validation

Run:

```powershell
.\venv\Scripts\python.exe scripts\audit_frozen_forecast_integrity.py
```

Run targeted tests:

```powershell
.\venv\Scripts\python.exe -m pytest -q `
  tests/test_forecast_dataset_service.py `
  tests/test_demand_forecast_model_service.py `
  tests/test_frozen_model_artifact_service.py `
  tests/test_frozen_snapshot_model_service.py `
  tests/test_operational_forecast_orchestrator.py
```

The validation must prove:

- Training stops before June.
- A future target cannot change an earlier feature row.
- Feature order matches the artifact.
- Preprocessing is not refit.
- Every horizon has a fitted model.
- The selected candidate beats its baseline.
- Residual uncertainty is positive.
- The artifact hash matches the approved release when configured.

## 20. Limitations

- Production accuracy is not established.
- The common SCADA archive is short.
- Source semantics and engineering units require confirmation.
- WAPE is not implemented.
- Error slicing by hour and temperature band is not implemented.
- Formal dataset versioning is incomplete.
- Code and dependency versions are not stored in the artifact.
- No production model registry exists.
- No formal approval workflow exists.
- No automated drift monitor exists.
- No automated rollback exists.
- Joblib artifacts must come from a trusted source.
