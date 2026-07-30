# Live SCADA Snapshot Experiment

## Purpose

This branch tests WGDSS parsing and frozen-model inference against immutable
Excel/OSI trend-export packages. An imported file is replayed as a
**simulated-live import**. It is read-only decision support, not a live SCADA
connection, and it has no command or dispatch capability.

The stable June replay is preserved at tag `pre-scada-baseline`. Experimental
work is isolated on branch `experiment/live-scada-snapshot`.

## Architecture

- `ExcelSnapshotScadaProvider` implements the existing `GridProvider`
  architecture and exposes a partial snapshot when utility variables are
  missing.
- Timestamps are interpreted in `America/Port_of_Spain`.
- Interval exports use overlap-weighted hourly aggregation. Point samples use
  their effective interval to the following sample.
- The latest experiment boundary is the latest timestamp shared by demand,
  temperature, corrected spin, and TRA.
- Native `.xlsx`, `.csv`, and `.zip` packages are accepted. Uploads are
  extension checked, size limited, and staged under a random server filename.
- The exact uploaded source, raw records, and cleaned audit records are saved
  separately under
  `backend/var/live_scada_sessions/<session-id>/`.
- No experiment row is written to the normal WGDSS database.
- Optional current/forecast weather uses the existing demand-exposure weighted
  Trinidad and Tobago aggregation. It is captured once per session and enters
  model features only when its timestamps align with the SCADA issue.
- Retrospective holdout scoring excludes newly fetched live weather because it
  was not available at the simulated inference cutoff.
- `FrozenSnapshotModelService` accepts only a serialized, previously fitted
  artifact with October-May training metadata. The uploaded snapshot never
  enters training, scaling, model selection, or preprocessing.
- The SCADA Test graph reuses the Overview load-chart component and marks the
  observed/forecast boundary explicitly.

## Evaluation Modes

- **Latest as live:** the latest aligned demand/TRA row is the issue boundary.
  All six direct hourly forecasts are future values. Accuracy remains pending
  until a later file provides matching actuals.
- **Accuracy holdout:** the final 3, 6, or 12 imported hours are hidden from
  inference. They are used only after prediction to report MAE, RMSE, MAPE,
  and horizon errors. This is a retrospective test, not a live forecast.

## Configuration

```env
LIVE_SCADA_SNAPSHOT_PATH=C:\Users\Bhave\Downloads\20260723.zip
LIVE_SCADA_SESSION_ROOT=var/live_scada_sessions
LIVE_SCADA_UPLOAD_ROOT=var/live_scada_uploads
LIVE_SCADA_UPLOAD_MAX_BYTES=52428800
LIVE_SCADA_MODEL_ARTIFACT_PATH=
FROZEN_DEMAND_MODEL_ARTIFACT_PATH=var/models/wgdss-demand-v5.joblib
```

Run a session through the `SCADA Test` tab, `POST
/api/v1/experiments/live-scada-snapshot/sessions/run`, or:

```powershell
cd backend
.\venv\Scripts\python.exe scripts\run_live_scada_snapshot.py C:\Users\Bhave\Downloads\20260723.zip
```

The configured-path endpoint remains for scripted tests. Interactive tests use:

`POST /api/v1/experiments/live-scada-snapshot/sessions/upload`

with multipart fields `file`, `use_weather`, `evaluation_mode`, and
`holdout_hours`.

## Frozen Artifact Contract

The released joblib artifact uses the canonical WGDSS v2 frozen-artifact
contract and contains direct +1h through +6h estimators, immutable transforms,
chronological validation evidence, and October-May training metadata. Hash
pinning remains available through
`FROZEN_DEMAND_MODEL_ARTIFACT_SHA256`. If validation fails, the test bench
fails closed to a clearly labelled persistence reference.

## Items Requiring T&TEC / OSI Confirmation

- Exact semantics and engineering units for all tags.
- Validation bounds and accepted quality mappings.
- `GSYS SYSTEM_ONLN_TOTAL` interpretation as TRA.
- Availability/TA tag and source when absent from a supplied package.
- Approved frozen model artifact and its signed release process.
- Operational freshness limits and reserve policy.
- Approved file-retention period and production authentication/authorization
  for upload access.
