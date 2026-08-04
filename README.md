# T&TEC Weather-Based Generation Decision Support System

The T&TEC Weather-Based Generation Decision Support System (WGDSS) is a
read-only advisory application. It combines grid evidence, weather data,
demand forecasts, generation-need probability, and operator guidance.

WGDSS does not control generation equipment. It does not send commands,
setpoints, or acknowledgements to Supervisory Control and Data Acquisition
(SCADA) or AspenTech OSI systems. An operator must review every suggestion and
perform any operational action through approved T&TEC procedures.

## 1. Handover Status

This repository is an **integration-ready prototype**. It is not a production
control system. The release candidate tag `v1.0-handover-rc1` records the last
formal tagged baseline. Changes after that tag require a new review and tag.

| Capability | Status | Important boundary |
| --- | --- | --- |
| React control-room dashboard | Implemented | Uses the versioned FastAPI API. |
| Weather observations and forecasts | Implemented | Hosted public services; availability is not guaranteed. |
| Weighted Trinidad and Tobago weather | Implemented prototype | Weights require T&TEC approval. |
| Historical SCADA file import and replay | Implemented prototype | Historical exports are not a live feed. |
| Batch SCADA file import | Partially implemented | Requires an approved external scheduler and source process. |
| Excel, CSV, and ZIP snapshot experiment | Demonstration | Sessions stay separate from normal replay data. |
| Demand forecast inference | Implemented prototype | Uses an approved, hash-pinned artifact when supplied. |
| Generation-need probability | Implemented prototype | Policy values require operations approval. |
| Advisory capacity planner | Implemented prototype | Does not start or stop generation. |
| SQLite local database | Implemented | Development and replay use. |
| PostgreSQL configuration | Partially implemented | Production deployment, backup, and restore are not verified. |
| Live SCADA connection | Proposed | No live connector is present. |
| AspenTech OSI or AVEVA PI transport | Proposed | The historian boundary fails closed and has no transport. |
| Authentication and authorization | Not implemented | Do not expose this build to an untrusted network. |
| TLS, reverse proxy, secret store | Not implemented | Required before production deployment. |
| Central monitoring and alert routing | Not implemented | Local structured logging exists. |
| Automatic generator control | Not implemented | It must remain outside WGDSS scope. |

Read [NotImplementedRegister.md](docs/NotImplementedRegister.md) and
[KnownRisksAndOpenDecisions.md](docs/KnownRisksAndOpenDecisions.md) before an
integration or production decision. Placeholder reserve, probability,
generation-block, unit, and quality values are not approved T&TEC policy.

## 2. Architecture

```text
Browser (React, TypeScript, Leaflet, Chart.js)
    |
    | HTTP / JSON through /api/v1
    v
FastAPI routers and Pydantic schemas
    |
    +--> Dashboard aggregation and advisory services
    +--> WeatherProvider abstraction
    |      +--> Open-Meteo primary
    |      +--> MET Norway and NOAA GFS forecast consensus
    |      +--> WeatherAPI.com optional fallback
    +--> GridProvider abstraction
    |      +--> MockGridProvider demonstration
    |      +--> HistoricalScadaReplayProvider
    |      +--> BatchScadaExportProvider
    |      +--> HistorianGridProvider disabled boundary
    +--> Frozen forecast model inference and capacity risk
    |
    v
SQLAlchemy + Alembic --> SQLite local / PostgreSQL-compatible configuration
```

The frontend uses one dashboard snapshot request for the main workspaces. The
canonical endpoint is `GET /api/v1/dashboard/snapshot`. Compatibility aliases
under `/api` remain for the current dashboard and storm routes.

Training and inference are separate. The FastAPI process loads an existing
fitted artifact. It does not retrain a model during a request. Historical
replay aligns source intervals by timestamp and `available_at` before it builds
cutoff-safe forecast features.

Detailed architecture: [SystemArchitecture.md](docs/SystemArchitecture.md).

## 3. Repository Structure

```text
backend/
  app/                 FastAPI, providers, services, schemas, models, database
  alembic/             Ordered database migrations
  scripts/             Import, replay, training, export, and audit commands
  tests/               Backend, data, model, API, and integration tests
  var/                 Git-ignored runtime data and model artifacts
frontend/
  src/                 React application, components, services, types, and data
  public/              Static browser assets
docs/                  Canonical handover and retained technical references
scripts/               Cross-component local launcher
.github/workflows/     Continuous integration
START_WGDSS.cmd        Windows launcher wrapper
RUNBOOK.md             Day-to-day developer and replay commands
```

## 4. Tested Toolchain and Host Requirements

Use the tested major versions. Do not use an unreviewed upgrade during handoff.

| Item | Tested or enforced version | Requirement status |
| --- | --- | --- |
| Python | 3.12 in CI; 3.13.2 in the audited local environment | Use Python 3.12 for reproducible handoff work. |
| pip | 24.3.1 audited locally | Supplied with Python. |
| Node.js | 22 in CI; 22.22.3 used by local npm commands | Required for frontend work. |
| npm | 10.9.8 audited locally | Required. Use `npm ci` for locked installs. |
| Git | 2.43.0 audited locally | Required. No minimum is enforced in code. |
| SQLite | Python 3 standard-library driver | Default local database. |
| PostgreSQL | No server version is verified | Optional target; requires DBA approval. |
| Browser | Chromium-based Chrome or Edge | Exact tested browser build was not recorded. |
| Windows | Windows 10 or 11 with PowerShell | Primary local workflow. |
| Linux | Ubuntu GitHub Actions runner | Tests and builds only. |
| macOS | Not verified | Requires validation before support. |

No hardware benchmark exists. For local development, use at least 4 logical
CPU cores, 8 GB RAM, and 2 GB free disk in addition to source datasets. This is
a development recommendation, not a measured production sizing result. Large
SCADA exports and retained experiment sessions require additional disk space.

Internet access is required for dependency installation, weather services,
National Hurricane Center metadata, and NASA map imagery. Runtime weather and
map functions degrade when those services or the network are unavailable.

Mandatory programs:

- Git.
- Python 3.12 and pip.
- Node.js 22 and npm 10.
- PowerShell for the one-command Windows launcher.

Optional programs:

- PostgreSQL and approved database administration tools.
- An approved external scheduler for batch import and forecast refresh.
- A production reverse proxy, secret store, identity provider, monitoring
  platform, and backup system. None is supplied in this repository.

## 5. Clone and Configure

### Windows PowerShell

```powershell
git clone https://github.com/BhavB13/TTEC-WGDSS.git
cd TTEC-WGDSS
Copy-Item .\backend\.env.example .\backend\.env
Copy-Item .\frontend\.env.example .\frontend\.env.local
```

### Linux or macOS shell

```bash
git clone https://github.com/BhavB13/TTEC-WGDSS.git
cd TTEC-WGDSS
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env.local
```

Never commit `.env`, `.env.local`, credentials, SCADA exports, databases,
session data, or model artifacts.

## 6. Install and Start

### One-command Windows development start

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\Start-WGDSS.ps1
```

Use `-NoBrowser` to skip browser launch. You can also double-click
`START_WGDSS.cmd` from the repository root.

### Manual Windows installation

Backend terminal:

```powershell
cd backend
py -3.12 -m venv venv
.\venv\Scripts\python.exe -m pip install --upgrade pip
.\venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\venv\Scripts\python.exe -m alembic upgrade head
.\venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Frontend terminal:

```powershell
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

### Manual Linux or macOS installation

Backend terminal:

```bash
cd backend
python3.12 -m venv venv
./venv/bin/python -m pip install --upgrade pip
./venv/bin/python -m pip install -r requirements-dev.txt
./venv/bin/python -m alembic upgrade head
./venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Frontend terminal:

```bash
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

The PowerShell launcher is Windows-only. The backend and frontend manual
commands are portable. macOS support remains unverified.

## 7. Ports, URLs, and Health Checks

| Service | Default |
| --- | --- |
| Frontend development server | `http://127.0.0.1:5173` |
| FastAPI | `http://127.0.0.1:8000` |
| OpenAPI UI | `http://127.0.0.1:8000/docs` |
| API health | `http://127.0.0.1:8000/api/v1/health` |
| Dashboard snapshot | `http://127.0.0.1:8000/api/v1/dashboard/snapshot` |

PowerShell verification:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
Invoke-RestMethod http://127.0.0.1:8000/api/v1/dashboard/snapshot
Invoke-WebRequest http://127.0.0.1:5173
```

Expected result: every request returns HTTP 200. The dashboard must identify
mock, replay, batch, experimental, observed, and forecast data correctly.

Stop development services with `Ctrl+C` in each terminal. The launcher opens
separate command windows; close those windows to stop those processes.

## 8. Environment Variables

`backend/.env.example` is the complete safe template. Every backend setting is
defined in `backend/app/core/config.py`. The frontend reads one optional key.
The values below are safe examples, not production approvals.

### Application, database, logging, and browser access

```dotenv
APP_NAME=T&TEC Weather-Based Generation Decision Support System
API_V1_PREFIX=/api/v1
DATABASE_URL=sqlite:///./wgdss.db
DB_ECHO=false
DB_POOL_SIZE=5
DB_MAX_OVERFLOW=10
DB_POOL_RECYCLE_SECONDS=1800
LOG_LEVEL=INFO
LOG_JSON=true
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
DATABASE_AUTO_CREATE=false
SNAPSHOT_PERSISTENCE_ENABLED=true
DATA_STALE_AFTER_SECONDS=5400
```

### Weather, map-supporting services, and aggregation

```dotenv
OPEN_METEO_BASE_URL=https://api.open-meteo.com/v1/forecast
OPEN_METEO_ARCHIVE_URL=https://archive-api.open-meteo.com/v1/archive
OPEN_METEO_SINGLE_RUNS_URL=https://single-runs-api.open-meteo.com/v1/forecast
REPLAY_WEATHER_MODELS=ecmwf_ifs025,gfs_global,icon_global
REPLAY_WEATHER_RUN_AVAILABILITY_LAG_HOURS=6
REPLAY_WEATHER_CACHE_TTL_SECONDS=21600
MET_NORWAY_BASE_URL=https://api.met.no/weatherapi/locationforecast/2.0/compact
MET_NORWAY_USER_AGENT=TTEC-WGDSS/1.0 (+https://www.ttec.co.tt/)
WEATHER_API_BASE_URL=https://api.weatherapi.com/v1
WEATHER_API_KEY=
ENABLE_WEATHERAPI_FALLBACK=false
WEATHER_TIMEOUT_SECONDS=10
WEATHER_RETRY_ATTEMPTS=3
WEATHER_RETRY_BACKOFF_SECONDS=0.75
WEATHER_CACHE_TTL_SECONDS=300
WEATHER_CONSENSUS_TIMEOUT_SECONDS=12
OPEN_METEO_DAILY_REQUEST_LIMIT=9000
WEATHER_API_MONTHLY_REQUEST_LIMIT=90000
DEFAULT_LATITUDE=10.5953
DEFAULT_LONGITUDE=-61.3372
WEATHER_SITE_ALTITUDE_METERS=12
TEMPERATURE_AGGREGATION_ENABLED=true
TEMPERATURE_AGGREGATION_MIN_WEIGHT_COVERAGE_PERCENT=70
TEMPERATURE_AGGREGATION_POLICY_STATUS=PROTOTYPE_UNCONFIRMED
NHC_CURRENT_STORMS_URL=https://www.nhc.noaa.gov/CurrentStorms.json
NHC_STORM_TRACKING_TIMEOUT_SECONDS=10
NHC_STORM_TRACKING_CACHE_TTL_SECONDS=900
NHC_USER_AGENT=TTEC-WGDSS/1.0 (+https://www.ttec.co.tt/)
```

### Grid, calibration, replay, and forecast periods

```dotenv
GRID_PROVIDER=mock
GRID_STALE_AFTER_SECONDS=30
MODEL_FORECAST_STALE_AFTER_SECONDS=7200
FORECAST_EXTRA_HOLIDAY_DATES=
CALIBRATION_DATA_ZIP_PATH=
CALIBRATION_AUTO_IMPORT=false
DEMO_REPLAY_ENABLED=true
DEMO_REPLAY_AUTO_SEED=true
DEMO_DATASET_YEAR=2025
DEMO_REPLAY_MONTH=6
MODEL_TRAINING_START_DATE=2025-10-01
MODEL_TRAINING_END_DATE=2026-05-31
SIMULATED_LIVE_START_DATE=2026-06-01
SIMULATED_LIVE_END_DATE=2026-06-30
JUNE_REPLAY_ARCHIVE_START_DATE=2026-06-01
JUNE_REPLAY_ARCHIVE_END_DATE=2026-06-30
SCADA_REPLAY_ARCHIVE_PATH=
SCADA_HISTORICAL_WEATHER_BACKFILL=false
```

### SCADA import quality and reporting policy

```dotenv
SCADA_STRICT_QUALITY_VALUES=Good
SCADA_CONDITIONAL_QUALITY_VALUES=Other
SCADA_MIN_HOURLY_COVERAGE=0.90
SCADA_MAX_HOURLY_COVERAGE=1.05
SCADA_EXPECTED_REPORTING_START=
SCADA_EXPECTED_REPORTING_END=
```

These are prototype rules. T&TEC and the OSI owner must approve source quality
codes, reporting windows, stale-data limits, timestamp semantics, and units.

### Generation-need and advisory capacity policy

```dotenv
OPERATING_POLICY_STATUS=PROTOTYPE_UNCONFIRMED
CAPACITY_RISK_REQUIRED_RESERVE_MW=30
CAPACITY_RISK_WATCH_PROBABILITY_THRESHOLD=0.20
CAPACITY_RISK_PREPARE_PROBABILITY_THRESHOLD=0.50
CAPACITY_RISK_ADD_GENERATION_PROBABILITY_THRESHOLD=0.80
FAST_START_UNIT_CAPACITY_MW=15
FAST_START_MAX_CAPACITY_MW=30
FAST_START_LEAD_TIME_MINUTES=20
HEAVY_START_MIN_CAPACITY_MW=60
HEAVY_START_MAX_CAPACITY_MW=120
HEAVY_START_LEAD_TIME_MINUTES=60
CAPACITY_PLAN_SMALL_BLOCK_ID=small-fast-start
CAPACITY_PLAN_SMALL_BLOCK_LABEL=Small fast-start set
CAPACITY_PLAN_SMALL_BLOCK_CAPACITY_MW=15
CAPACITY_PLAN_SMALL_STARTABLE_COUNT=3
CAPACITY_PLAN_SMALL_STARTUP_LEAD_MINUTES=20
CAPACITY_PLAN_SMALL_VERIFICATION_STATUS=UNCONFIRMED
CAPACITY_PLAN_HEAVY_BLOCKS_MW=
CAPACITY_PLAN_HEAVY_STARTUP_LEAD_MINUTES=60
CAPACITY_PLAN_HEAVY_VERIFICATION_STATUS=UNCONFIGURED
CAPACITY_PLAN_CONTEXT_TTL_SECONDS=900
CAPACITY_PLAN_MAX_CONTEXTS=128
```

No value in this section is an approved T&TEC operating rule. Empty heavy
capacity disables megawatt-specific heavy-set guidance.

### Snapshot experiment, frozen model, and batch import

```dotenv
LIVE_SCADA_SNAPSHOT_PATH=
LIVE_SCADA_SESSION_ROOT=var/live_scada_sessions
LIVE_SCADA_UPLOAD_ROOT=var/live_scada_uploads
LIVE_SCADA_UPLOAD_MAX_BYTES=52428800
LIVE_SCADA_MODEL_ARTIFACT_PATH=
FROZEN_DEMAND_MODEL_ARTIFACT_PATH=var/models/wgdss-demand-v5.joblib
FROZEN_DEMAND_MODEL_ARTIFACT_SHA256=
SCADA_BATCH_INPUT_DIR=var/scada_batch/inbox
SCADA_BATCH_STATE_PATH=var/scada_batch/state.json
SCADA_BATCH_FILE_STABLE_SECONDS=60
```

Set the frozen artifact hash only after model review. The loader verifies the
hash before joblib deserialization and fails closed on mismatch.

### Future read-only historian boundary

```dotenv
HISTORIAN_READ_ONLY_ENABLED=false
HISTORIAN_ENDPOINT=
HISTORIAN_AUTH_MODE=
HISTORIAN_CA_CERT_PATH=
HISTORIAN_TAG_MAP_JSON=
HISTORIAN_UNITS_JSON=
HISTORIAN_QUALITY_POLICY=
HISTORIAN_NETWORK_ZONE=
HISTORIAN_STALE_AFTER_SECONDS=300
```

Do not enable this boundary until T&TEC Operational Technology (OT),
cybersecurity, and the OSI owner approve the interface and all mappings. The
repository does not implement historian transport.

### Frontend

```dotenv
VITE_API_BASE_URL=
```

Leave this blank for the Vite `/api` proxy. Set it only when an approved,
separately hosted API is used. Vite embeds this value into the browser build.
It must never contain a secret.

Full setting semantics: [ConfigurationReference.md](docs/ConfigurationReference.md).

### API keys and optional AI services

The default WGDSS configuration does not require a paid API key. Open-Meteo,
MET Norway, the National Hurricane Center, and NASA Global Imagery Browse
Services (GIBS) use the access methods documented in
[ExternalServices.md](docs/ExternalServices.md).

WeatherAPI is an optional backend fallback. A developer can enable it as
follows:

1. Copy `backend/.env.example` to `backend/.env`.
2. Obtain a key from the developer's own approved WeatherAPI account.
3. Set `WEATHER_API_KEY=<developer-owned-key>` in `backend/.env`.
4. Set `ENABLE_WEATHERAPI_FALLBACK=true`.
5. Restart the backend.
6. Call `GET /api/v1/health` and confirm the provider status.

Do not put this key in `frontend/.env.local` or a `VITE_*` setting. Vite embeds
such values in the browser bundle. Production deployments must inject the key
from the approved secret manager instead of a repository file.

The active demand forecast uses a fitted local model artifact. It does not call
OpenAI, Gemini, Anthropic, or another hosted artificial intelligence (AI)
service. Therefore, this release has no AI-service key setting. If a future
team adds a hosted AI service, it must:

1. Implement a reviewed backend provider or adapter.
2. Define a provider-specific backend setting in `backend/app/core/config.py`.
3. Add a blank safe entry to `backend/.env.example`.
4. Store the real value only in `backend/.env` for local work or in the approved
   production secret manager.
5. Keep all browser requests behind a WGDSS backend endpoint.
6. Add timeout, retry, quota, redaction, audit, and failure-mode tests.
7. Document the provider, data handling, cost boundary, and disable procedure.

Never commit a real provider key. If a key is exposed, revoke or rotate it
before continuing deployment. The final handoff archive is generated from
tracked Git files, so ignored `.env` and `.env.local` files are not included.

## 9. Database Setup and Migration

The default local database is SQLite. SQLAlchemy also accepts a reviewed
PostgreSQL URL through `DATABASE_URL`.

Apply the complete migration chain:

```powershell
cd backend
.\venv\Scripts\python.exe -m alembic upgrade head
.\venv\Scripts\python.exe -m alembic current
.\venv\Scripts\python.exe -m alembic check
```

Linux or macOS uses `./venv/bin/python` in the same commands. The current
migration head is `4e1f2a3b5c84`.

For PostgreSQL, an approved database administrator must supply the host,
database, service identity, secret method, TLS rule, retention, backup, and
restore process. A connection pattern is:

```text
postgresql+psycopg2://<user>:<password>@<host>:<port>/<database>
```

Do not place a real URL in Git. Do not copy a SQLite database into PostgreSQL.
Production PostgreSQL migration and restore have not been validated.

## 10. Model Artifact and Data Requirements

The frozen direct-horizon artifact is intentionally excluded from Git.
Transfer it through an approved path to:

```text
backend/var/models/wgdss-demand-v5.joblib
```

Record and configure its reviewed SHA-256 in
`FROZEN_DEMAND_MODEL_ARTIFACT_SHA256`. The current technical state is described
in [MODEL_ARTIFACT_STATUS.md](docs/MODEL_ARTIFACT_STATUS.md). Technical
validation is not operational or T&TEC engineering approval.

Historical SCADA replay expects the approved mapping for these five supplied
trend-export names:

| Source name | Current prototype use | Unit | Confirmation |
| --- | --- | --- | --- |
| `PTL132 GENERATION TOTALS` | System demand/load proxy | MW assumed | T&TEC/OSI required |
| `MHO132 AVERAGE AMBIENT TEMPERATURE` | Ambient temperature | degrees C assumed | T&TEC/OSI required |
| `GSYS SYSTEM_CORRECTED_SPIN_TOTAL` | Corrected system spin | MW assumed | T&TEC/OSI required |
| `GSYS SYSTEM_AVAIL_TOTAL` | Available capacity | MW assumed | T&TEC/OSI required |
| `GSYS SYSTEM_ONLN_TOTAL` | Total Running Availability (TRA) / online capacity | MW assumed | T&TEC/OSI required |

Required source columns are `Pen Index`, `Name`, `Start Time`, `End Time`,
`Min Time`, `Min Value`, `Max Time`, `Max Value`, `Avg Value`, and `Quality`.
The importer uses `Avg Value` as the interval value and preserves raw values,
quality, provenance, and hashes.

The importer:

- parses source timestamps in Trinidad and Tobago local time;
- aligns intervals by timestamp, never by row number;
- uses duration-weighted overlap for irregular intervals;
- preserves duplicates and provenance while preventing duplicate normalized
  imports by source identity and content;
- records gaps, low coverage, conditional quality, malformed values, and
  reporting-window exceptions;
- does not backward-fill a required future value into an earlier forecast;
- builds a forecast only when its source intervals were available by the issue
  time; and
- fails safely when required demand, capacity, quality, artifact, or weather
  evidence is missing or stale.

Sample source archives, runtime databases, and experiment sessions are not part
of a normal Git clone. The handoff owner must transfer approved datasets
separately, record hashes and extraction dates, and apply retention rules.

## 11. Data Import and Model Commands

Run commands from `backend` with the environment-specific Python executable.

```powershell
# Calibration archive
.\venv\Scripts\python.exe scripts\import_calibration_data.py C:\path\to\data.zip

# Raw SCADA CSV import
.\venv\Scripts\python.exe scripts\import_scada_csv.py C:\path\to\export.csv

# Full preflight, import, alignment, training rows, and replay forecast
.\venv\Scripts\python.exe scripts\run_scada_replay_pipeline.py C:\path\to\scada-export.zip

# Optional approved reporting boundaries
.\venv\Scripts\python.exe scripts\run_scada_replay_pipeline.py `
  --reporting-start "<ISO-8601-start>" `
  --reporting-end "<ISO-8601-end>" `
  C:\path\to\scada-export.zip

# Batch inbox processing
.\venv\Scripts\python.exe scripts\run_scada_batch.py

# Separate controlled training workflow
.\venv\Scripts\python.exe scripts\build_forecast_training_rows.py
.\venv\Scripts\python.exe scripts\train_demand_forecast_model.py

# Export and audit an approved candidate artifact
.\venv\Scripts\python.exe scripts\export_frozen_demand_model.py `
  --output var\models\wgdss-demand-v5.joblib
.\venv\Scripts\python.exe scripts\audit_frozen_forecast_integrity.py

# Isolated immutable snapshot experiment
.\venv\Scripts\python.exe scripts\run_live_scada_snapshot.py `
  C:\path\to\scada-snapshot.zip
```

Do not train in the FastAPI process. Do not use June simulated-live or later
actual values in training, scaling, feature fitting, model selection, or
validation for a forecast issued before those values existed.

## 12. Development, Test, Build, and Security Commands

Backend, from `backend`:

```powershell
.\venv\Scripts\python.exe -m ruff check app scripts tests
.\venv\Scripts\python.exe -m pip_audit -r requirements.txt
.\venv\Scripts\python.exe -m pytest -q
.\venv\Scripts\python.exe -m alembic upgrade head
.\venv\Scripts\python.exe -m alembic check
.\venv\Scripts\python.exe scripts\audit_frozen_forecast_integrity.py
```

Frontend, from `frontend`:

```powershell
npm ci
npm audit --audit-level=high
npm run typecheck
npm test
npm run build
npm run preview
```

`npm run build` writes `frontend/dist`. The repository does not supply a
production web server or process manager. Do not use Vite as a production
server without an approved deployment design.

Continuous integration runs backend lint, dependency audit, tests, migrations,
frontend dependency audit, strict TypeScript checks, tests, and build.

## 13. API Surface

The source-verified OpenAPI surface contains:

- `GET /api/v1/health`
- `GET /api/v1/dashboard/snapshot`
- `GET /api/v1/weather/current`
- `GET /api/v1/weather/forecast`
- `GET /api/v1/grid/status`
- `GET /api/v1/recommendations`
- `GET /api/v1/storm/tracking`
- `GET /api/v1/replay/status`
- `POST /api/v1/replay/control`
- `POST /api/v1/capacity-plan/evaluate`
- `GET /api/v1/experiments/live-scada-snapshot/status`
- `GET /api/v1/experiments/live-scada-snapshot/sessions/latest`
- `POST /api/v1/experiments/live-scada-snapshot/sessions/run`
- `POST /api/v1/experiments/live-scada-snapshot/sessions/upload`

Authentication is not implemented. Bind local development to loopback and do
not expose these endpoints to an untrusted network. Complete request and
response contracts: [APIReference.md](docs/APIReference.md).

## 14. Failure and Safety Behavior

- Weather calls use timeouts, retries, caching, usage ceilings, provider
  fallback, and quality labels. Critical grid decisions do not depend on map
  tiles.
- Missing or invalid grid evidence reduces quality or makes capacity risk
  unavailable. The system must not invent live SCADA values.
- A stale or bad-quality current TRA value prevents a trusted capacity plan.
- A missing, changed, or incompatible frozen model artifact fails closed.
- Historical replay and static snapshot data always retain replay or
  experimental labels.
- The historian provider remains disabled until its approved read-only
  configuration is complete.
- Database persistence failure can degrade a dashboard snapshot without
  converting replay or mock data into live evidence.

See [TroubleshootingGuide.md](docs/TroubleshootingGuide.md) for symptom-based
checks and [OperationsManual.md](docs/OperationsManual.md) for controlled
procedures.

## 15. Security and Production Limitations

This prototype has no user authentication or role enforcement. It has no TLS
termination, production secret manager, network-zone deployment, centralized
audit store, or production backup process. It must remain on a trusted local
development host until those controls exist.

Production work must provide:

1. Read-only SCADA or OSI service identity and least-privilege access.
2. Approved tag, unit, quality, timestamp, stale-data, and backfill semantics.
3. Network segmentation, firewall rules, TLS, certificate lifecycle, and
   secret storage.
4. Authentication, authorization, session handling, and audit retention.
5. PostgreSQL topology, migration approval, backup, restore, and recovery tests.
6. Central logs, metrics, alerts, on-call ownership, and incident procedures.
7. Signed or controlled model and dataset release records.
8. Grid Operations approval for reserve policy, generation blocks, lead times,
   outage inputs, and advisory wording.
9. Operator acceptance testing and training.

Never place SCADA credentials, OSI endpoints, API keys, personal paths, real
exports, or private certificates in Git.

## 16. Maintenance Duties

The assigned owners must:

- review dependency and security audit results;
- apply and test database migrations;
- monitor weather-provider terms, quotas, and schema changes;
- review data freshness, gaps, quality, units, and timestamp alignment;
- retain raw imports and source hashes under the approved retention policy;
- evaluate forecasts by horizon against chronological baselines;
- approve, hash, deploy, and roll back model artifacts separately from code;
- keep the SCADA and OSI interface read-only;
- review risk and guidance policy with Grid Operations;
- run backup and restore tests after the production database exists; and
- update canonical documentation with every release.

Proposed owners and schedules: [MaintenanceAndOwnership.md](docs/MaintenanceAndOwnership.md).

## 17. Known Limitations and Future Work

- Historical exports support replay and prototype validation only.
- The available historical period is not sufficient evidence of all seasons,
  outages, holidays, dispatch states, or extreme weather.
- Archived weather observations are not equivalent to issued historical
  forecasts unless issuance-time evidence exists.
- Model repository validation is not formal business or engineering approval.
- Generation-unit roster, outage, derate, maintenance, fuel, and startup rules
  are incomplete or unconfirmed.
- Current capacity planning is aggregate and advisory.
- Multi-worker shared state for capacity-plan contexts is not implemented.
- Map and public weather services can fail outside T&TEC control.
- Production performance, availability, recovery, and browser support targets
  are not approved.

The prioritized backlog is in [NEXT_TASKS.md](NEXT_TASKS.md).

## 18. Documentation and Handoff Order

Start with [docs/README.md](docs/README.md), then review:

1. [NotImplementedRegister.md](docs/NotImplementedRegister.md)
2. [SystemOverview.md](docs/SystemOverview.md)
3. [SystemArchitecture.md](docs/SystemArchitecture.md)
4. [TechnicalComponentInventory.md](docs/TechnicalComponentInventory.md)
5. [InstallationGuide.md](docs/InstallationGuide.md)
6. [ConfigurationReference.md](docs/ConfigurationReference.md)
7. [OperationsManual.md](docs/OperationsManual.md)
8. [SCADAIntegrationGuide.md](docs/SCADAIntegrationGuide.md)
9. [OSIIntegrationGuide.md](docs/OSIIntegrationGuide.md)
10. [ForecastingAndMLDesign.md](docs/ForecastingAndMLDesign.md)
11. [RiskAndSuggestionLogic.md](docs/RiskAndSuggestionLogic.md)
12. [SecurityGuide.md](docs/SecurityGuide.md)
13. [TestingAndValidation.md](docs/TestingAndValidation.md)
14. [HandoverChecklist.md](docs/HandoverChecklist.md)
15. [FinalAuditAndHandoffReport.md](docs/FinalAuditAndHandoffReport.md)

## 19. Ownership and Contacts

| Responsibility | Owner | Contact |
| --- | --- | --- |
| Product and operational acceptance | `<T&TEC owner required>` | `<contact required>` |
| Grid Operations policy | `<Grid Operations owner required>` | `<contact required>` |
| SCADA source and tag semantics | `<SCADA owner required>` | `<contact required>` |
| AspenTech OSI administration | `<OSI owner required>` | `<contact required>` |
| Cybersecurity approval | `<Cybersecurity owner required>` | `<contact required>` |
| Database and backup | `<Database owner required>` | `<contact required>` |
| Forecast model approval | `<Model owner required>` | `<contact required>` |
| Application maintenance | `<Application owner required>` | `<contact required>` |

Do not complete these placeholders without an approved assignment record.
