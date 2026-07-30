# WGDSS Repository Context

## Purpose and boundary

T&TEC Weather-Based Generation Decision Support System (WGDSS) is a control-room advisory application for Control Engineers, Generation Operations, data/ML engineers, and maintainers. It combines grid/SCADA evidence, weather, demand forecasting, capacity risk, and an auditable capacity-start suggestion; the operator makes any decision through approved T&TEC procedures. It is **not** a production dispatch system: it has no start, stop, setpoint, acknowledgement, or other SCADA/OSI control path, and its normal dashboard data is simulated or historical replay rather than live telemetry.

## Architecture at a glance

- **Frontend:** React 18 + TypeScript + Vite, Tailwind, Leaflet, and Chart.js. `src/pages/Dashboard.tsx` composes Overview, Grid Operations, Weather, Demand Forecast, Risk, Guidance, Analytics, and Live SCADA Test workspaces. It calls the API; it never accesses the database. The wind-map visual separately calls Open-Meteo from the browser.
- **Backend:** Python/FastAPI/Pydantic application with routers, services, provider abstractions, SQLAlchemy models, Alembic migrations, pandas/NumPy/scikit-learn forecasting, and joblib frozen-model artifacts. Canonical API prefix: `/api/v1`; compatibility aliases under `/api` remain for dashboard/storm routes.
- **Storage:** SQLite is the local default (`wgdss.db`; path depends on working directory). PostgreSQL configuration/support exists but has not been deployment-verified. Alembic owns schema changes. Frozen model artifacts live under `backend/var/models/` and are not tracked by Git.
- **Inputs/integrations:** Open-Meteo primary weather; MET Norway and Open-Meteo NOAA GFS consensus/cross-check; optional WeatherAPI fallback; NASA GIBS map imagery; National Hurricane Center storm metadata. SCADA is implemented only as read-only CSV/ZIP import, batch files, and isolated Excel/CSV/ZIP experiments. `HistorianGridProvider` is deliberately configuration-disabled and transport-free: no AspenTech OSI/PI connection exists.
- **Core flow:** file/raw interval data -> validation and duration-weighted hourly alignment -> leakage-safe as-of features -> frozen direct +1h...+6h demand inference/uncertainty -> probability that `TRA - actual demand` is below the reserve target -> hypothetical capacity plan -> dashboard evidence and advisory suggestion.

## Important repository layout

- `backend/app/` — FastAPI code: `api/` routes, `services/` business/forecast/SCADA/risk logic, `providers/` external-data boundaries, `models/` SQLAlchemy entities, `schemas/` request/response models, `core/config.py` settings, and `database/` engine/session setup.
- `backend/alembic/` and `backend/alembic.ini` — database migrations; use Alembic, not ad-hoc schema edits.
- `backend/scripts/` — supervised import, replay, batch ingestion, training, frozen export, integrity-audit, and demo seeding commands. These are intentionally outside request handling.
- `backend/tests/` — pytest coverage for providers, import/alignment, replay, forecasts, risk/capacity plan, frozen model, and API behavior.
- `backend/var/` — runtime state/artifacts; do not assume contents are versioned.
- `frontend/src/` — dashboard page, components/charts, API client, types, data/map layers, styles, and Vitest tests.
- `scripts/Start-WGDSS.ps1` and `START_WGDSS.cmd` — local launcher.
- `docs/` — canonical handover documentation plus legacy/reference material; start at `docs/README.md`.
- Root `CURRENT_STATUS.md`, `NEXT_TASKS.md`, and `RUNBOOK.md` — current state, ordered work, and working procedures. The worktree is already dirty; preserve unrelated changes.

## Current status (2026-07-27)

- **Working/demo-validated:** React dashboard; FastAPI snapshot API; weather consensus/fallback; mock grid; deterministic demo archive; persistent June replay; historical SCADA file ingestion with hashes, raw provenance/quality, duplicate protection, interval-overlap resampling, reconciliation, and leakage gates; direct +1h...+6h forecast artifacts; frozen model inference and integrity checks; capacity-risk probability and hypothetical aggregate capacity planning; batch SCADA-export workflow; maps/storms; migrations and automated tests.
- **Data mode:** local default is `MockGridProvider`, explicitly `SIMULATED`. With `DEMO_REPLAY_ENABLED=true`, June comes from a persistent replay, using imported five-tag history where available or deterministic synthetic data otherwise. Batch files are labelled `BATCH_SCADA_EXPORT`; none are a live SCADA feed.
- **In progress/next:** obtain >=12 months of engineering-approved five-tag history; confirm tag semantics, units, timezone/interval rules, and `Other`/`Questionable` quality mapping; obtain genuinely issued historical weather forecasts; approve Trinidad holiday/event data; validate/review model results; select/approve a read-only historian/interface; add an approved unit/capacity/outage roster; move capacity-plan cache to shared expiring storage for multi-worker use; add monitoring, backups, access control, and production deployment controls.
- **Known limits/broken for production:** no live SCADA/OSI transport, authentication/authorization, TLS/secrets manager, central monitoring, verified PostgreSQL deployment, backups/restore, production packaging, model registry/drift monitoring, formal approval/UAT, browser E2E/accessibility/visual/performance tests, or production unit/outage data. The June export is short historical replay/calibration evidence only; tag units/meaning remain unconfirmed and full five-tag capacity evidence ends June 26. Do not call forecasts or policy values production-approved.
- **Prototype policy:** reserve target 30 MW; risk bands; 15 MW small block, three blocks, and 20-minute lead time are unconfirmed. Heavy-block MW guidance is disabled. Corrected Spin is a separate imported quantity, not `TRA - demand`.

## Run locally

From the repository root, the simple launcher is:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\Start-WGDSS.ps1
```

Manual backend:

```powershell
cd backend
venv\Scripts\python.exe -m pip install -r requirements-dev.txt
venv\Scripts\python.exe -m alembic upgrade head
venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Manual frontend (separate terminal):

```powershell
cd frontend
npm install
npm run dev
```

Dashboard: `http://localhost:5173`; API docs: `http://localhost:8000/docs`. For normal validation, run `backend\venv\Scripts\python.exe -m pytest -q` and `backend\venv\Scripts\python.exe -m alembic check`, then from `frontend`, `npm test` and `npm run build`.

## Documentation map

Read the smallest appropriate set; source code wins if documentation conflicts.

| Need | Read |
| --- | --- |
| Entry point, scope, data modes, no-control boundary | `README.md`, `docs/README.md`, `docs/SystemOverview.md` |
| Runtime layers, providers, data flow | `docs/SystemArchitecture.md`, `docs/TechnicalComponentInventory.md` |
| Local setup, config, operations, troubleshooting | `RUNBOOK.md`, `docs/InstallationGuide.md`, `docs/ConfigurationReference.md`, `docs/OperationsManual.md`, `docs/TroubleshootingGuide.md` |
| API, database, field definitions | `docs/APIReference.md`, `docs/DatabaseDesign.md`, `docs/DataDictionary.md` |
| SCADA files, OSI/historian boundary, security/confirmations | `docs/SCADAIntegrationGuide.md`, `docs/OSIIntegrationGuide.md`, `docs/SCADA_OSI_CONTEXT.md`, `docs/SCADA_OSI_CONFIRMATION_REGISTER.md`, `docs/SCADA_OSI_READ_ONLY_SECURITY.md` |
| Forecast, replay, model lifecycle, integrity | `docs/HistoricalDataAndMLGuide.md`, `docs/ForecastingAndMLDesign.md`, `docs/SCADA_WEATHER_MATH_UPGRADE_PLAN.md`, `docs/DEMO_REPLAY.md`, `docs/ML_FORECAST_INTEGRITY_AUDIT.md` |
| Risk, suggestions, grid operations, dashboard behavior | `docs/RiskAndSuggestionLogic.md`, `docs/GridOperationsLayer.md`, `docs/FrontendGuide.md` |
| Tests, release, security, ownership, blockers | `docs/TestingAndValidation.md`, `docs/DeploymentAndRelease.md`, `docs/SecurityGuide.md`, `docs/MaintenanceAndOwnership.md`, `docs/KnownRisksAndOpenDecisions.md` |
| Which docs are legacy/outdated/empty | `docs/DocumentationAuditReport.md` |

`docs/Architecture.md` and `docs/DatabaseSchema.md` are empty legacy placeholders; `docs/BackendArchitecture.md` and `docs/FrontendArchitecture.md` are outdated/partial. Prefer the canonical files above.

## High-risk areas and non-negotiable rules

- Before **any** change, read `AGENTS.md`, `CURRENT_STATUS.md`, `NEXT_TASKS.md`, and `RUNBOOK.md`; preserve existing user changes and keep dashboard/snapshot compatibility unless explicitly changing the contract.
- Before touching SCADA, forecasting, timestamps/availability, weather replay, or probability logic, read `docs/SCADA_OSI_CONTEXT.md` and `docs/SCADA_WEATHER_MATH_UPGRADE_PLAN.md` first. Preserve raw intervals; align by duration-weighted overlap; do not use row order, rounded availability, or exact-hour lookup.
- Keep observation time, source `available_at`, and forecast issue time distinct. Never leak future demand, TA, TRA, Spin, observed weather, or post-event data into an as-of feature/forecast. Never mix synthetic and SCADA source regimes silently.
- Do not train/refit in FastAPI requests. Runtime is frozen inference only; missing/invalid artifacts must fail closed, not trigger a substitute runtime model. Scheduled refreshes require reviewed data and chronological baseline gates.
- Do not imply replay, upload, batch, mock, or historical data is live SCADA. Do not implement a historian connector or change tags/units/quality gates/reserve/start policy/provider settings until the confirmation register and read-only security controls are approved.
- Never add automatic generator control, start/stop/shutdown advice execution, acknowledgements, or write paths. Capacity plans are hypothetical operator-facing advisory calculations only.
- SQLite files, local databases, joblib models, and experiment sessions are runtime/sensitive artifacts; root and `backend` database paths can be confused. Do not assume they belong in source control or are safe to overwrite.
