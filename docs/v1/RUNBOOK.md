# Runbook

## Startup

One-command local launch from the repository root:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\Start-WGDSS.ps1

Alternatively, double-click `START_WGDSS.cmd`. See
`docs/LAUNCH_AND_DEPLOYMENT.md` for setup behavior and production-deployment
boundaries.

Manual startup:

Backend:

```powershell
cd backend
venv\Scripts\python.exe -m pip install -r requirements-dev.txt
venv\Scripts\python.exe -m alembic upgrade head
venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Frontend:

```powershell
cd frontend
npm install
npm run dev
```

UI: `http://localhost:5173`
API docs: `http://localhost:8000/docs`

## Core Validation

Backend:

```powershell
cd backend
venv\Scripts\python.exe -m ruff check app scripts tests
venv\Scripts\python.exe -m pip_audit -r requirements.txt
venv\Scripts\python.exe -m pytest -q
venv\Scripts\python.exe -m alembic check
```

Frontend:

```powershell
cd frontend
npm audit --audit-level=high
npm run typecheck
npm test
npm run build
```

## Historical SCADA Replay

Historical exports are a prototype/replay input, not a live SCADA feed. Supply
one filename-independent ZIP archive or CSV files containing the five required
tags and overlapping timestamps. For the supplied June archive:

```powershell
cd backend
venv\Scripts\python.exe -m alembic upgrade head
venv\Scripts\python.exe scripts\run_scada_replay_pipeline.py `
  --backfill-weather C:\Users\<user>\Downloads\junescadadata.zip
```

When the export owner supplies an explicit reporting window, pass its ISO-8601
boundaries so spillover records are retained but flagged:

```powershell
venv\Scripts\python.exe scripts\run_scada_replay_pipeline.py `
  --reporting-start "<approved-window-start>" `
  --reporting-end "<approved-window-end>" `
  C:\path\to\scada-export.zip
```

WGDSS never infers those boundaries from a filename or month label.

For separate CSV exports:

```powershell
cd backend
venv\Scripts\python.exe scripts\run_scada_replay_pipeline.py `
  C:\exports\demand.csv C:\exports\ambient-temperature.csv `
  C:\exports\spinning-reserve.csv C:\exports\available-capacity.csv `
  C:\exports\online-capacity.csv
```

The pipeline performs a preflight before database mutation. It rejects missing
required tags or fewer than eight interval-aligned usable hourly samples. It
normalizes two-digit timestamps and tag whitespace, deduplicates CSV content,
resamples by duration-weighted interval overlap, preserves quality, builds
direct 1h-through-6h datasets,
compares chronological baselines and ML candidates, and stores a forecast for
the exact current June replay cursor. `Other` remains conditionally usable and
never becomes `Good`.

The pipeline also reconciles persisted demand snapshots against the preserved
raw intervals. Its summary reports the selected alignment method, candidate
chronological errors, matched hours, and mismatches. A mismatch means the
derived hourly table must be reviewed before it is used for model validation.

Timestamp meanings are intentionally separate:

- `timestamp`: civil-hour bucket used for historical display and model targets.
- `available_at`: exact end of the latest source interval contributing to that
  bucket.
- forecast issue time: first model clock at which `available_at` has passed.

Historical charts may show post-event actuals at their observation hour. Model
features and replay forecasts must only use rows whose `available_at` is at or
before the simulated issue time.

The dashboard replay-date control advertises only complete, quality-accepted
five-tag days. Selecting a date seeks the simulated-live cursor to midnight,
pauses playback, and runs the same frozen forecast/risk path used at the latest
cursor. Use Play or Step to advance through that day. Use `Sync Now` or
`Return to Latest SCADA` to return to the latest usable interval. The supplied
archive currently offers complete selectable days from June 3 through June 26,
with June 11, 16, and 21 omitted because of source gaps.

`--backfill-weather` makes one free Open-Meteo Archive API request for the SCADA
date range and stores observed feature-time weather. It does not fabricate
issued historical forecasts. When no archived forecast run is available, the
dataset builds a past-observation hourly weather baseline and marks its quality.

Re-run the pipeline after the simulated replay cursor changes if direct
per-horizon artifacts are required at that exact cursor. If none matches, the
dashboard uses its cutoff-safe replay forecast and never substitutes a model
trained through a later source row.

## Supervised Forecast Refresh

Run this from an operator-approved external scheduler, never from the API
process:

```powershell
cd backend
venv\Scripts\python.exe scripts\refresh_demand_forecast.py
```

The command requires 48 Good-quality SCADA snapshots by default and skips when
no newer snapshot exists. A skip is a safe result, not an error. Use `--force`
only after deliberate review.

The full candidate tournament is intentionally an offline/scheduled operation;
it must never run inside a dashboard request. It performs expanding-window
selection for every 1-6 hour horizon and may take several minutes on a laptop.
The dashboard continues to use the last persisted, validated artifact while it
runs.

After new SCADA snapshots have passed ingestion/alignment validation, retrain
from `backend` with:

```powershell
venv\Scripts\python.exe scripts\build_forecast_training_rows.py
venv\Scripts\python.exe scripts\train_demand_forecast_model.py
```

Review the printed MAE, RMSE, MAPE, peak error, selected baseline, and model
mode for all six horizons. ML is activated only when its newest chronological
holdout MAE and RMSE are both at least 2% better than the selected baseline.
Otherwise `BASELINE_ACTIVE` is the expected safe outcome. Also inspect
`candidate_metrics.temperature_analysis`, `candidate_metrics.input_quality`,
and `candidate_metrics.active.interval_coverage` in model status before using a
new artifact for replay demonstrations.

The current training history is historical OSI export data from October 2025
through June 2026. It supports calibration and replay only. Do not label the
result as a live T&TEC forecast or trigger any control action from it.

Variable or specially declared public holidays can be supplied in `backend/.env`
as a comma-separated list of `YYYY-MM-DD` values using
`FORECAST_EXTRA_HOLIDAY_DATES`. Have operations engineering approve those dates
before retraining.

## Frozen Model Release

The direct 1-6 hour prototype is packaged as an inference-only artifact.
Generate it only after the October-May rows and stored model-selection evidence
have passed review:

```powershell
cd backend
venv\Scripts\python.exe scripts\export_frozen_demand_model.py `
  --output var\models\wgdss-demand-v5.joblib
```

The command prints the artifact SHA-256, schema, model version, exact training
range, row count, and horizons. Schema v3 can package either a validated fitted
model or a reproducible baseline for each horizon. The loader rejects a
training end after May 31, 2026 or metadata indicating that a new snapshot
entered training. Joblib files are deployment artifacts and are intentionally
excluded from Git.

After release review, pin the exact printed hash in `backend/.env`:

```dotenv
FROZEN_DEMAND_MODEL_ARTIFACT_PATH=var/models/wgdss-demand-v5.joblib
FROZEN_DEMAND_MODEL_ARTIFACT_SHA256=52c5c7363837a9d4d6c030c71319650a3480c448f9e29bf2c062e5873507bacf
```

The hash is verified before deserialization. A missing, corrupt, incompatible,
post-May-trained, or hash-mismatched artifact makes direct operational
forecasting unavailable. It must not trigger runtime retraining.

The reviewed artifact state is `TECHNICALLY_VALIDATED_PROTOTYPE`. This means
that repository integrity and historical replay checks passed. It does not
mean operational approval or T&TEC engineering approval. Read
`docs/MODEL_ARTIFACT_STATUS.md` before transferring or replacing the artifact.

## Intermittent SCADA Export Batch

Place completed `.csv` or `.zip` exports in the configured inbox, then run:

```powershell
cd backend
venv\Scripts\python.exe scripts\run_scada_batch.py
```

Recommended batch dashboard settings:

```dotenv
GRID_PROVIDER=batch_scada_export
DEMO_REPLAY_ENABLED=false
SCADA_BATCH_INPUT_DIR=var/scada_batch/inbox
SCADA_BATCH_STATE_PATH=var/scada_batch/state.json
SCADA_BATCH_FILE_STABLE_SECONDS=60
```

The worker:

- waits until each file has stopped changing for the configured stability time;
- imports unseen hashes and preserves raw quality/provenance;
- rebuilds duration-weighted hourly snapshots;
- advances the complete-data watermark from all five accepted fields;
- waits for the aligned issue boundary instead of forecasting from an
  unfinished civil hour;
- retries a failed issue without reimporting or skipping the source boundary;
- advances the successful-forecast watermark only after all six frozen
  horizons persist;
- writes a machine-readable state/run summary; and
- labels the source `BATCH_SCADA_EXPORT`, never live SCADA.

This command is suitable for an approved external scheduler. It must not be
run inside a FastAPI request or used to imply a continuous OSI connection.
Renaming an already processed file does not reimport it because deduplication
uses source content hashes. A `WAITING_FOR_ISSUE_BOUNDARY` result is expected
when the latest interval is complete but its aligned issue time is still in the
future.

## Before Editing

1. Run `git status --short` and preserve unrelated user changes.
2. Read `CURRENT_STATUS.md` and `NEXT_TASKS.md`.
3. If touching SCADA, forecasting, or probability logic, read
   `docs/SCADA_OSI_CONTEXT.md` first, then
   `docs/SCADA_WEATHER_MATH_UPGRADE_PLAN.md`.
4. Keep mock/dashboard compatibility unless the task explicitly changes the contract.

## Operational Notes

- Backend dependencies include `numpy`, `scikit-learn`, `joblib`, and
  `openpyxl`. Import paths use standard-library CSV/ZIP readers and `openpyxl`.
- The historical SCADA math pipeline is validated for replay. The active grid
  provider remains `MockGridProvider`, so dashboard grid data is simulated and
  not valid for live dispatch.
- Use the smallest relevant test slice and record any skipped verification in the handoff.
