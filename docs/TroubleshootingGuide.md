# Troubleshooting Guide

## 1. Safe Diagnostic Sequence

1. Record the exact symptom.
2. Record the time.
3. Record the active Git branch and commit.
4. Run `git status --short`.
5. Record the active dashboard mode and replay cursor.
6. Check ports 8000 and 5173.
7. Check `/api/v1/health`.
8. Record `X-Request-ID`.
9. Check backend output and browser console.
10. Run the smallest relevant test.
11. Back up data before a destructive action.

Do not hide missing evidence with a synthetic value.

## 2. Backend Does Not Start

| Check | Expected | Failure action |
| --- | --- | --- |
| Current directory | `backend` for manual start | Change to `backend` |
| Python path | `backend\venv\Scripts\python.exe` exists | Recreate the moved virtual environment |
| Imports | FastAPI, SQLAlchemy, and Uvicorn import | Install `requirements-dev.txt` |
| Port 8000 | Free or owned by this repository | Identify the owner before stopping it |
| Settings | `backend/.env` parses | Restore a valid value |
| Database | Engine can connect | Use the database section |
| Migration | Current revision is head | Use the migration section |

Start command:

```powershell
cd backend
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Common moved-environment error:

```text
Fatal error in launcher: Unable to create process
```

Fix:

1. Stop the backend.
2. Delete only `backend\venv`.
3. Recreate it with Python 3.12.
4. Install `requirements-dev.txt`.

Do not delete `wgdss.db`.

## 3. Frontend Does Not Start

| Symptom | Likely cause | Check | Action |
| --- | --- | --- | --- |
| `npm` not found | Node.js is not on `PATH` | `node --version`; `npm --version` | Install approved Node.js |
| Dependency resolution fails | `node_modules` differs from lock file | `npm ci` output | Remove only `node_modules`, then run `npm ci` |
| Port 5173 is busy | Another Vite process is active | `Get-NetTCPConnection -LocalPort 5173` | Identify the process |
| Blank browser page | Runtime JavaScript error | Browser console | Fix the first runtime error |
| API calls fail | Backend or proxy mismatch | Network panel and `VITE_API_BASE_URL` | Restore local proxy configuration |

Validation:

```powershell
cd frontend
npm test
npm run build
npm run dev -- --host 127.0.0.1
```

Open `http://localhost:5173`.

## 4. `React is not defined`

| Check | Rule |
| --- | --- |
| `frontend/vite.config.ts` | Uses automatic JSX runtime |
| Runtime namespace calls | `React.useMemo`, `React.Fragment`, and similar calls require a runtime namespace import |
| Named hooks | Import `useMemo`, `useState`, or `useEffect` directly when used directly |
| Type references | Use type imports for `ReactNode`, `ComponentProps`, and similar types |

Run `npm run build` after the fix.

A successful TypeScript build does not prove that a runtime namespace reference
exists. Open the page and check the console.

## 5. Database Failure

| Symptom | Check | Action |
| --- | --- | --- |
| Health says database unhealthy | `DATABASE_URL` and backend output | Restore the reviewed URL |
| SQLite file is empty or unexpected | Backend working directory | Start from `backend` |
| PostgreSQL connection refused | Host, port, service, and network through approved tools | Escalate to database administrator |
| Authentication failed | Secret source and account status | Do not print the password; use approved secret recovery |
| Disk error | Target disk capacity and permissions | Stop writes and escalate |

Verification:

```powershell
Invoke-RestMethod http://localhost:8000/api/v1/health
```

Do not redirect the application to another database to make health green.

## 6. Migration Failure

| Check | Command | Expected |
| --- | --- | --- |
| Current revision | `python -m alembic current` | `4e1f2a3b5c84` |
| Repository heads | `python -m alembic heads` | One head |
| Model drift | `python -m alembic check` | No new upgrade operations |

Run from `backend`:

```powershell
.\venv\Scripts\python.exe -m alembic current
.\venv\Scripts\python.exe -m alembic heads
.\venv\Scripts\python.exe -m alembic check
```

| Symptom | Cause | Action |
| --- | --- | --- |
| Wrong SQLite schema | Alembic opened another relative file | Correct working directory and `DATABASE_URL` |
| Multiple heads | Migration branch conflict | Review migration ancestry |
| Pending operations | Model differs from migration head | Create or restore a reviewed migration |
| Missing table after startup | `create_all()` and migration paths diverged | Apply migrations; do not depend on auto-create |

Do not run `alembic stamp` without a schema review and backup.

## 7. Missing or Invalid Environment Variable

| Symptom | Setting area | Action |
| --- | --- | --- |
| Settings validation error | Boolean, integer, or float format | Restore the format in `backend/.env.example` |
| WeatherAPI fallback fails | `WEATHER_API_KEY` and enable flag | Disable fallback or provide approved secret |
| Experiment run returns `409` | `LIVE_SCADA_SNAPSHOT_PATH` | Configure an immutable source or use upload |
| Model is unavailable | Artifact path or hash | Restore approved artifact and SHA-256 |
| Browser calls wrong API | `VITE_API_BASE_URL` | Leave blank for local proxy or set approved origin |

Backend settings load at process start.

Frontend settings load at Vite start and production build.

Restart the affected service after a change.

## 8. Weather Provider Failure

| Check | Expected | Failure meaning |
| --- | --- | --- |
| `/api/v1/health` provider fields | Operational, configured, or intentionally disabled | Provider or quota problem |
| `/api/v1/weather/current` | Required normalized fields | All current providers failed when absent |
| `/api/v1/weather/forecast?days=1` | Hourly list | Forecast consensus failed when absent |
| Provider usage | Below local limit | Local request ceiling reached |
| MET Norway User-Agent | Identifiable value | Source can reject request |

Actions:

1. Check request timeout and provider logs.
2. Check internet access.
3. Check source status outside WGDSS through an approved method.
4. Check the configured URL.
5. Preserve valid fallback and cache labels.

Do not set missing humidity, rain, or cloud to zero without quality evidence.

## 9. Only One Weather Forecast Source Appears

| Check | Meaning |
| --- | --- |
| `source_count` | Number of contributing providers |
| `source_names` | Provider identities |
| `source_sync_status` | `COMPLETE` or `DEGRADED` |
| `field_source_counts` | Sources available per field |
| Spread values | Provider disagreement |

One source can remain usable.

The UI must label it as degraded.

Check MET Norway, Open-Meteo GFS, provider timeouts, and timestamp
reconciliation.

## 10. SCADA Unavailable

| Mode | Current source | Correct response |
| --- | --- | --- |
| Default grid | Mock provider | Label as mock |
| Replay | Historical imported source | Label as historical replay |
| Batch | Stable periodic export | Label as batch, not live |
| Experiment | Static uploaded source | Label as experiment |
| Historian | No transport implemented | Fail closed |

Checks:

- Source file exists.
- Source hash is recorded.
- Required tags are present.
- Quality is accepted.
- Latest `available_at` is valid.
- Grid provider matches the intended mode.

Do not claim that the current repository has live SCADA.

## 11. OSI Unavailable

The current `HistorianGridProvider` is a fail-closed placeholder.

| Check | Expected current value |
| --- | --- |
| `HISTORIAN_READ_ONLY_ENABLED` | `false` |
| `HISTORIAN_ENDPOINT` | Blank |
| Approved transport | Not implemented |
| `GRID_PROVIDER=historian` | Runtime failure |

If the UI claims live OSI data:

1. Stop the deployment.
2. Set the provider to `mock` or approved batch mode.
3. Disable the historian boundary.
4. Restart.
5. Escalate the false source label.

Do not invent an endpoint or credential.

## 12. Stale Data

| Field | Check |
| --- | --- |
| Weather | `data_quality.observed_at`, `age_seconds`, `is_stale` |
| Grid | `grid_observed_at`, `grid_age_seconds`, `grid_is_stale` |
| Forecast | Model issue time and `MODEL_FORECAST_STALE_AFTER_SECONDS` |
| TRA | Current observation, age, source, and quality in `capacity_plan` |

Actions:

1. Confirm the active display clock.
2. Confirm replay versus present mode.
3. Confirm source and receive times.
4. Stop capacity-risk use when current TRA is stale.
5. Preserve the stale warning.

New valid evidence must clear staleness.

## 13. Incorrect Timestamps

| Symptom | Likely cause | Check |
| --- | --- | --- |
| Four-hour offset | UTC and Trinidad local time mixed | Offset in API and source |
| Date shifts at midnight | Naive and aware time mixed | Conversion boundary |
| Forecast begins before issue | Forecast issue or valid time wrong | `forecast_weather_issued_at` |
| Future source row appears current | Availability time ignored | `available_at` |
| Replay date differs from source | Display clock and source year mapping differ | Time-context labels |

Rules:

- SCADA source time uses `America/Port_of_Spain`.
- Use timestamps, not row numbers.
- Keep observation, availability, issue, and target times separate.
- Do not compare naive and aware values without conversion.

## 14. Incorrect Hourly Alignment

| Check | Correct behavior |
| --- | --- |
| Irregular interval | Allocate by overlap with each civil hour |
| Value | Use interval `Avg Value` |
| Duplicate interval | Record duplicate evidence |
| Coverage | Apply configured minimum and maximum |
| Quality | Preserve source quality |
| Missing hour | Show a gap or degraded row |

For the June 20 2:00 AM regression, run the relevant alignment tests and compare
the hourly snapshot with source intervals.

Do not map the nearest source row by position.

Do not silently average already duplicated records.

## 15. Missing Model Artifact

| Check | Setting or file |
| --- | --- |
| Configured path | `FROZEN_DEMAND_MODEL_ARTIFACT_PATH` |
| File exists | `backend/var/models/*.joblib` or approved path |
| Hash | `FROZEN_DEMAND_MODEL_ARTIFACT_SHA256` |
| Metadata | Model version and training period |

Correct response:

- Use an explicitly accepted baseline when the service supports it.
- Otherwise show model unavailable.

Do not retrain automatically during an API request.

## 16. Feature-Order or Feature-Schema Mismatch

| Symptom | Check | Action |
| --- | --- | --- |
| Artifact loads but inference fails | Artifact feature profile | Restore matching artifact and feature service |
| Wrong forecast without exception | Feature names and order | Compare artifact metadata with constructed input |
| Missing horizon | Artifact horizon map | Use supported horizon or release a validated artifact |
| Unexpected null feature | Input evidence and imputation contract | Fix source or use documented preprocessing |

Run:

```powershell
cd backend
.\venv\Scripts\python.exe -m pytest -q tests\test_frozen_snapshot_model_service.py tests\test_live_scada_feature_service.py
```

Do not refit preprocessing on uploaded SCADA data.

## 17. Model Load Failure

| Error | Meaning | Action |
| --- | --- | --- |
| File not found | Artifact path is wrong | Restore approved file |
| SHA-256 mismatch | Artifact differs from release pin | Quarantine file and restore approved artifact |
| Joblib or schema error | Artifact content is incompatible | Use prior approved artifact |
| Training policy error | Metadata violates October-May policy | Reject artifact |

Model artifact deserialization is a trust boundary.

Load only reviewed local artifacts.

## 18. Forecast Failure

| Check | Required evidence |
| --- | --- |
| Issue boundary | Current or replay as-of timestamp |
| Demand history | Required lags exist before issue |
| Weather | Issued or past-only forecast evidence |
| Model | Valid artifact or accepted baseline |
| Uncertainty | Chronological residual evidence |
| Status | Model, fallback, or unavailable |

Actions:

1. Read `model_status`.
2. Read fallback reason.
3. Confirm source rows do not extend past the issue time.
4. Confirm training and simulated-live periods do not overlap.
5. Run the frozen forecast integrity audit.

Do not use later actual demand as a forecast.

## 19. Risk Stays Near 0 or 100

| Check | Why |
| --- | --- |
| Current TRA | Wrong capacity anchor shifts all risk |
| Forecast demand | Wrong point forecast shifts mean |
| Forecast uncertainty | Too small or too large spread saturates probability |
| Required reserve | Prototype policy shifts threshold |
| Horizon | Wrong target time compares different states |
| Stale quality | Old evidence should make risk unavailable |
| Probability method | Must match documented formula version |

Run chronological backtests.

Inspect probability calibration, not only classification accuracy.

Do not clamp a suspicious probability into a preferred visual range.

## 20. Dashboard Values Do Not Match Source Data

| Layer | Check |
| --- | --- |
| Raw import | Source hash, row, raw value, and quality |
| Clean import | Parsed value and engineering-unit warning |
| Hourly snapshot | Interval overlap and coverage |
| Provider | Selected grid or weather provider |
| API | Snapshot ID, mode, and time context |
| Frontend | Field mapping and display rounding |

Use one `snapshot_id` for one comparison.

Compare like with like:

- Source interval value to raw import.
- Duration-weighted hour to normalized snapshot.
- API value to its source time.
- UI value to API field after display rounding.

## 21. API Schema Mismatch

| Symptom | Check | Action |
| --- | --- | --- |
| Frontend TypeScript error | `frontend/src/types` versus Pydantic schema | Update types and component in one reviewed change |
| Runtime field is undefined | API response and optional field handling | Add safe optional handling |
| FastAPI response validation fails | Service output versus response model | Correct service or schema contract |
| Legacy route differs | Alias registration | Use canonical `/api/v1` route |

Check `/openapi.json`.

Run backend and frontend tests after a contract change.

## 22. Cache Returns Stale Values

| Cache | Default | Bypass or reset |
| --- | --- | --- |
| Current and forecast weather | 300 seconds | Dashboard `force_refresh=true` where supported, or restart |
| Replay weather | 21600 seconds | Source/cursor key change or restart |
| Storm tracking | 900 seconds | `force_refresh=true` |
| Replay forecast evidence | In-process cursor/source cache | New cursor/source or restart |
| Capacity-plan context | 900 seconds | Obtain a new dashboard snapshot |

Checks:

1. Compare response timestamp with display clock.
2. Check source and fallback label.
3. Check cache key inputs.
4. Check process restart time.

Do not disable all caches to fix one invalid key.

## 23. SCADA Upload Fails

| Symptom | Rule |
| --- | --- |
| `413` | File exceeds `LIVE_SCADA_UPLOAD_MAX_BYTES` |
| `415` | Extension is not `.xlsx`, `.csv`, or `.zip` |
| `422` empty | File has zero bytes |
| `422` parser | Header, worksheet, timestamp, or required field is invalid |
| `422` model | Inference boundary or feature evidence is unusable |

The default maximum is 52,428,800 bytes.

The staging file is deleted after processing.

The isolated session stores its own source copy and reports.

## 24. Map Overlay Is Missing or Misaligned

| Symptom | Check |
| --- | --- |
| Cloud layer absent | NASA GIBS request, date, layer name, and supported zoom |
| Rain layer absent | NASA GPM tile response |
| Tiles offset | Tile matrix set and coordinate order |
| Half-rendered map | Leaflet container resize |
| Overlay is over-sharp or blurry | Native zoom and interpolation |

Call Leaflet `invalidateSize()` after a hidden or resized map becomes visible.

The map must remain usable when an overlay fails.

## 25. Slow Dashboard Snapshot

| Cause | Evidence |
| --- | --- |
| Weather retries | Provider timeout logs |
| Archived model-run lookup | Replay weather logs |
| Cold model load | Artifact preload or first-request duration |
| Database startup | Initialization logs |
| Forced refresh | Query parameter |

Use request duration and request ID.

Do not remove quality or leakage checks to reduce response time.

## 26. Escalation Package

Collect:

- Error text.
- Time.
- Request identifier.
- Git branch and commit.
- Configuration with secrets removed.
- Database migration head.
- Active mode and cursor.
- Source hash.
- Model version and artifact hash.
- Provider status.
- Relevant sanitized logs.
- Smallest failing test.
- Actions already taken.

Send the package through `<approved incident channel>`.
