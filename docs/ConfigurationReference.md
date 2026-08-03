# Configuration Reference

## 1. Purpose

This document lists every environment setting that the current source code
reads.

The source of truth is `backend/app/core/config.py`.

## 2. Configuration Rules

- Backend settings load from `backend/.env`.
- Backend setting names are case-sensitive.
- Every backend setting has a code default.
- Frontend settings load from `frontend/.env.local`.
- Vite exposes every `VITE_*` value to the browser.
- Do not put a secret in a `VITE_*` setting.
- Backend environment changes require a backend restart.
- Frontend environment changes require a Vite restart. A production frontend
  must also be rebuilt.

Requirement values in this document have these meanings:

- **Optional:** The code has a usable default.
- **Conditional:** The setting is required only when the named function is
  enabled.
- **Confirmation:** A utility owner must approve the value before operational
  use.

The examples are syntax examples. They are not production values.

## 3. Application and Logging

| Name | Purpose | Requirement | Format | Code default | Example | Sensitive | Reader | Failure behavior |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `APP_NAME` | Set the FastAPI title and startup log name | Optional | Text | `T&TEC Weather-Based Generation Decision Support System` | Same as default | No | FastAPI application | Changes the displayed identity |
| `API_V1_PREFIX` | Set the canonical API prefix | Optional | URL path | `/api/v1` | `/api/v1` | No | FastAPI router registration | Clients fail when their route prefix does not match |
| `LOG_LEVEL` | Set the root Python log level | Optional | Python log level | `INFO` | `WARNING` | No | `logging_config.py` | An unknown value falls back to `INFO` |
| `LOG_JSON` | Select JSON or text standard-output logs | Optional | Boolean | `true` | `false` | No | `logging_config.py` | Invalid Boolean input stops settings validation |
| `CORS_ALLOWED_ORIGINS` | Allow browser origins | Optional | Comma-separated URLs | Local ports 5173 | `https://<frontend-host>` | Security-sensitive | FastAPI CORS middleware | Empty or rejected origins block browser calls; a `*` entry allows all origins, logs a warning, and disables credentialed cross-origin requests |

All rows in this document require a backend restart unless the row is in the
frontend section.

## 4. Database and Persistence

| Name | Purpose | Requirement | Format | Code default | Example | Sensitive | Reader | Failure behavior |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `DATABASE_URL` | Configure the SQLAlchemy engine | Optional locally; conditional for PostgreSQL | SQLAlchemy URL | `sqlite:///./wgdss.db` | `postgresql+psycopg2://<user>:<password>@<host>:5432/<db>` | Yes when it contains credentials | `database/engine.py` and Alembic | Bad URL or unavailable database stops database use |
| `DB_ECHO` | Log SQL statements | Optional | Boolean | `false` | `true` | No | `database/engine.py` | Invalid Boolean stops settings validation |
| `DB_POOL_SIZE` | Set non-SQLite pool size | Optional | Positive integer expected | `5` | `10` | No | `database/engine.py` | Invalid engine value can stop startup |
| `DB_MAX_OVERFLOW` | Set non-SQLite overflow connections | Optional | Integer | `10` | `20` | No | `database/engine.py` | Invalid engine value can stop startup |
| `DB_POOL_RECYCLE_SECONDS` | Recycle non-SQLite connections | Optional | Integer seconds | `1800` | `900` | No | `database/engine.py` | Invalid engine value can stop startup |
| `DATABASE_AUTO_CREATE` | Create missing tables at startup | Optional | Boolean | `true` | `false` | No | FastAPI lifespan | Failure is logged by startup only when initialization raises; use Alembic |
| `SNAPSHOT_PERSISTENCE_ENABLED` | Persist dashboard snapshot sections | Optional | Boolean | `true` | `false` | No | `DashboardService` | Disabling it leaves responses available but removes persistence |

`backend/.env.example` sets `DATABASE_AUTO_CREATE=false`. This differs from the
code default. The example favors controlled migrations.

## 5. Weather Sources

| Name | Purpose | Requirement | Format | Code default | Example | Sensitive | Reader | Failure behavior |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `OPEN_METEO_BASE_URL` | Set the primary forecast endpoint | Optional | HTTPS URL | Open-Meteo forecast URL | Same as default | No | `OpenMeteoProvider` | Provider fails and weather fallback logic runs |
| `OPEN_METEO_ARCHIVE_URL` | Set the historical archive endpoint | Optional | HTTPS URL | Open-Meteo archive URL | Same as default | No | Historical weather backfill | Backfill or archive weather fails |
| `OPEN_METEO_SINGLE_RUNS_URL` | Set the archived model-run endpoint | Optional | HTTPS URL | Open-Meteo single-runs URL | Same as default | No | Replay forecast weather service | Replay uses its safe fallback when available |
| `REPLAY_WEATHER_MODELS` | Select archived weather models | Optional | Comma-separated model identifiers | `ecmwf_ifs025,gfs_global,icon_global` | `gfs_global` | No | Replay forecast weather service | Unknown models can reduce or remove replay weather evidence |
| `REPLAY_WEATHER_RUN_AVAILABILITY_LAG_HOURS` | Delay model-run availability at a replay issue time | Optional | Integer hours | `6` | `6` | No | Replay forecast weather service | Bad values can break leakage-safe run selection |
| `REPLAY_WEATHER_CACHE_TTL_SECONDS` | Cache replay weather results | Optional | Integer seconds | `21600` | `3600` | No | Replay forecast weather service | Short values increase external requests |
| `MET_NORWAY_BASE_URL` | Set the MET Norway consensus endpoint | Optional | HTTPS URL | MET Norway compact URL | Same as default | No | `MetNorwayProvider` | Consensus source becomes unavailable |
| `MET_NORWAY_USER_AGENT` | Identify WGDSS to MET Norway | Operationally required for that provider | User-Agent text with contact | WGDSS public identifier | `WGDSS/1.0 (+<contact-url>)` | Contact may be sensitive | `MetNorwayProvider` | Provider can reject requests |
| `WEATHER_API_BASE_URL` | Set the WeatherAPI fallback endpoint | Optional | HTTPS URL | WeatherAPI v1 URL | Same as default | No | `WeatherAPIProvider` | Optional fallback fails |
| `WEATHER_API_KEY` | Authenticate to WeatherAPI | Conditional when fallback is enabled | Secret text | Blank | `<secret>` | Yes | `WeatherAPIProvider` | WeatherAPI fallback stays unusable |
| `ENABLE_WEATHERAPI_FALLBACK` | Enable the credentialed fallback | Optional | Boolean | `false` | `true` | No | `WeatherService` and health route | With no key, the configured fallback cannot run |
| `DEFAULT_LATITUDE` | Set the default Piarco reference latitude | Optional | Decimal degrees | `10.5953` | `10.5953` | No | Weather and dashboard routes | Out-of-range query validation fails |
| `DEFAULT_LONGITUDE` | Set the default Piarco reference longitude | Optional | Decimal degrees | `-61.3372` | `-61.3372` | No | Weather and dashboard routes | Out-of-range query validation fails |
| `WEATHER_SITE_ALTITUDE_METERS` | Set reference altitude for weather calls that use it | Optional | Integer metres | `12` | `12` | No | Weather providers | Bad value can reduce weather relevance |
| `WEATHER_TIMEOUT_SECONDS` | Limit one provider request | Optional | Positive number seconds | `10.0` | `15` | No | Weather providers | Very low values cause failover; bad values can raise request errors |
| `WEATHER_RETRY_ATTEMPTS` | Set provider attempts | Optional | Positive integer expected | `3` | `2` | No | `WeatherService` | Zero or low values reduce resilience |
| `WEATHER_RETRY_BACKOFF_SECONDS` | Set retry backoff base | Optional | Non-negative number seconds | `0.75` | `1.0` | No | `WeatherService` | Bad values can delay or break retry behavior |
| `WEATHER_CACHE_TTL_SECONDS` | Cache current and forecast weather | Optional | Integer seconds | `300` | `300` | No | `WeatherService` | Low values increase requests; stale values expire sooner |
| `WEATHER_CONSENSUS_TIMEOUT_SECONDS` | Limit consensus collection | Optional | Positive number seconds | `12.0` | `15` | No | Weather consensus logic | Slow sources are omitted |
| `OPEN_METEO_DAILY_REQUEST_LIMIT` | Apply an application request ceiling | Optional | Positive integer | `9000` | `8000` | No | `OpenMeteoProvider` | Provider stops new requests at the local limit |
| `WEATHER_API_MONTHLY_REQUEST_LIMIT` | Apply an application request ceiling | Optional | Positive integer | `90000` | `50000` | No | `WeatherAPIProvider` | Fallback stops new requests at the local limit |
| `TEMPERATURE_AGGREGATION_ENABLED` | Enable weighted regional weather aggregation | Optional | Boolean | `true` | `false` | No | `TemperatureAggregationService` | Dashboard uses non-aggregated weather when disabled |
| `TEMPERATURE_AGGREGATION_MIN_WEIGHT_COVERAGE_PERCENT` | Require a minimum point-weight coverage | Optional; confirmation before operations | Percent number | `70.0` | `80` | No | `TemperatureAggregationService` | Low coverage returns degraded or unavailable aggregation |
| `TEMPERATURE_AGGREGATION_POLICY_STATUS` | Label the weight policy | Confirmation | Text | `PROTOTYPE_UNCONFIRMED` | `APPROVED_<id>` | No | Aggregation response and dashboard | Label remains prototype when not approved |

The aggregation setting name says `TEMPERATURE`. The service applies the same
point weights to all supported regional weather fields.

## 6. Storm Tracking

| Name | Purpose | Requirement | Format | Code default | Example | Sensitive | Reader | Failure behavior |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `NHC_CURRENT_STORMS_URL` | Set the National Hurricane Center feed | Optional | HTTPS URL | NHC CurrentStorms URL | Same as default | No | `StormTrackingService` | Service returns unavailable after retries |
| `NHC_STORM_TRACKING_TIMEOUT_SECONDS` | Limit one NHC request | Optional | Positive number seconds | `10.0` | `15` | No | `StormTrackingService` | Timeout triggers retry or cached response |
| `NHC_STORM_TRACKING_CACHE_TTL_SECONDS` | Cache the last successful NHC response | Optional | Integer seconds | `900` | `900` | No | `StormTrackingService` | Low values increase source requests |
| `NHC_USER_AGENT` | Identify WGDSS to NHC | Optional | User-Agent text | WGDSS public identifier | `WGDSS/1.0 (+<contact-url>)` | Contact may be sensitive | `StormTrackingService` | Source can reject a poor identifier |

## 7. Calibration, Grid, and Freshness

| Name | Purpose | Requirement | Format | Code default | Example | Sensitive | Reader | Failure behavior |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `CALIBRATION_DATA_ZIP_PATH` | Locate calibration workbooks | Conditional when auto-import is enabled | File path | Blank | `C:\data\calibration.zip` | Operationally sensitive | FastAPI lifespan and calibration importer | Auto-import does not run when blank |
| `CALIBRATION_AUTO_IMPORT` | Import calibration data at startup | Optional | Boolean | `false` | `true` | No | FastAPI lifespan | Import errors are logged and startup continues |
| `DATA_STALE_AFTER_SECONDS` | Set the general snapshot stale threshold | Optional | Integer seconds | `5400` | `3600` | No | Dashboard quality logic | Old evidence receives stale status |
| `GRID_PROVIDER` | Select the grid provider | Optional | `mock`, `batch`, `batch_scada_export`, or `historian` | `mock` | `batch_scada_export` | No | `grid_provider_factory.py` | Unsupported values fail; historian fails closed without transport |
| `GRID_STALE_AFTER_SECONDS` | Set grid telemetry stale threshold | Optional | Integer seconds | `30` | `60` | No | Grid and dashboard quality logic | Old grid evidence is marked stale |
| `MODEL_FORECAST_STALE_AFTER_SECONDS` | Set forecast stale threshold | Optional | Integer seconds | `7200` | `7200` | No | Model status service | Old forecasts receive stale status |
| `FORECAST_EXTRA_HOLIDAY_DATES` | Add special forecast dates | Optional | Comma-separated `YYYY-MM-DD` | Blank | `2026-08-31` | No | Calendar feature logic | Invalid entries can be ignored or fail date parsing in the consumer |

## 8. Demonstration and Replay

| Name | Purpose | Requirement | Format | Code default | Example | Sensitive | Reader | Failure behavior |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `DEMO_REPLAY_ENABLED` | Enable the historical replay workspace | Optional | Boolean | `true` | `false` | No | Replay and dashboard services | Replay data is unavailable when disabled |
| `DEMO_REPLAY_AUTO_SEED` | Seed replay data at startup | Optional | Boolean | `true` | `false` | No | FastAPI lifespan | Seed errors are logged and startup continues |
| `DEMO_DATASET_YEAR` | Set the synthetic archive year | Optional | Four-digit integer | `2025` | `2025` | No | Demo replay seed service | Inconsistent dates can break period policy |
| `MODEL_TRAINING_START_DATE` | Set the first approved training date | Confirmation | ISO date | `2025-10-01` | `2025-10-01` | No | Data period policy and model services | Invalid or reversed period raises validation errors |
| `MODEL_TRAINING_END_DATE` | Set the last approved training date | Confirmation | ISO date | `2026-05-31` | `2026-05-31` | No | Data period policy and model services | Overlap with simulated-live period is rejected |
| `SIMULATED_LIVE_START_DATE` | Set simulated-live start | Confirmation | ISO date | `2026-06-01` | `2026-06-01` | No | Data period policy and replay services | Overlap with training is rejected |
| `SIMULATED_LIVE_END_DATE` | Set simulated-live end | Confirmation | ISO date | `2026-06-30` | `2026-06-30` | No | Data period policy and replay services | Invalid period is rejected |
| `JUNE_REPLAY_ARCHIVE_START_DATE` | Limit June archive start | Optional | ISO date | `2026-06-01` | Same as default | No | Replay availability service | Out-of-period source data is not selected |
| `JUNE_REPLAY_ARCHIVE_END_DATE` | Limit June archive end | Optional | ISO date | `2026-06-30` | Same as default | No | Replay availability service | Out-of-period source data is not selected |
| `DEMO_REPLAY_MONTH` | Select the replay month number | Optional | Integer 1 through 12 expected | `6` | `6` | No | Demo replay service | Bad month can fail date construction |
| `SCADA_REPLAY_ARCHIVE_PATH` | Locate an optional historical SCADA ZIP | Conditional for imported replay | File path | Blank | `C:\data\june.zip` | Operationally sensitive | Replay and archive services | Replay uses the seeded demonstration source when available |
| `SCADA_HISTORICAL_WEATHER_BACKFILL` | Request archive weather for SCADA replay | Optional | Boolean | `false` | `true` | No | Historical weather service | External archive failure leaves weather degraded |

## 9. Live SCADA Experiment, Model, and Batch Files

| Name | Purpose | Requirement | Format | Code default | Example | Sensitive | Reader | Failure behavior |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `LIVE_SCADA_SNAPSHOT_PATH` | Locate the immutable configured experiment source | Conditional for the run endpoint | File path | Blank | `C:\data\snapshot.xlsx` | Yes | Live SCADA experiment service | Run endpoint returns `409` when blank |
| `LIVE_SCADA_SESSION_ROOT` | Store isolated session records | Optional | Directory path | `var/live_scada_sessions` | `D:\wgdss\sessions` | Yes | Experiment repository | Write failure stops the experiment |
| `LIVE_SCADA_UPLOAD_ROOT` | Stage uploaded experiment files | Optional | Directory path | `var/live_scada_uploads` | `D:\wgdss\uploads` | Yes | Upload route | Directory or write failure returns `422` |
| `LIVE_SCADA_UPLOAD_MAX_BYTES` | Limit one uploaded file | Optional | Integer bytes | `52428800` | `52428800` | No | Upload route | Oversize upload returns `413` |
| `LIVE_SCADA_MODEL_ARTIFACT_PATH` | Override the model for the isolated experiment | Optional | File path | Blank | `var/models/<artifact>.joblib` | Integrity-sensitive | Experiment service | Missing or invalid override fails experiment inference |
| `FROZEN_DEMAND_MODEL_ARTIFACT_PATH` | Locate the reviewed forecast artifact | Conditional for frozen inference | File path | `var/models/wgdss-demand-v5.joblib` | Same as default | Integrity-sensitive | Frozen model service and startup preload | Missing file produces unavailable or fallback status |
| `FROZEN_DEMAND_MODEL_ARTIFACT_SHA256` | Pin the reviewed artifact | Recommended; required by reviewed release policy | 64-character SHA-256 | Blank | Current prototype: `52c5c7363837a9d4d6c030c71319650a3480c448f9e29bf2c062e5873507bacf` | No | Frozen model service | Hash mismatch fails closed before deserialization |
| `SCADA_BATCH_INPUT_DIR` | Locate periodic export inbox | Conditional for batch worker | Directory path | `var/scada_batch/inbox` | `D:\wgdss\inbox` | Yes | Batch worker and batch provider | No stable file means no new batch snapshot |
| `SCADA_BATCH_STATE_PATH` | Store batch watermarks | Conditional for batch worker | File path | `var/scada_batch/state.json` | `D:\wgdss\state.json` | Yes | Batch worker | Missing state starts without prior watermark; write failure stops safe progress |
| `SCADA_BATCH_FILE_STABLE_SECONDS` | Wait before reading a changed file | Optional | Integer seconds | `60` | `120` | No | Batch worker | Low values can read an incomplete export |

## 10. Future Historian Boundary

The repository contains a fail-closed provider boundary. It contains no
approved historian transport.

| Name | Purpose | Requirement | Format | Code default | Example | Sensitive | Reader | Failure behavior |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `HISTORIAN_READ_ONLY_ENABLED` | Permit use of an approved read-only boundary | Confirmation | Boolean | `false` | `false` | No | `HistorianGridProvider` | Provider remains disabled; `true` is not enough to create a transport |
| `HISTORIAN_ENDPOINT` | Identify an approved endpoint | Conditional after OT approval | URL or approved endpoint text | Blank | `<approved-read-only-endpoint>` | Yes | Historian provider | Blank or unapproved endpoint fails closed |
| `HISTORIAN_AUTH_MODE` | Select approved authentication | Conditional after OT approval | Approved identifier | Blank | `<approved-auth-mode>` | Security-sensitive | Historian provider | Blank or unsupported mode fails closed |
| `HISTORIAN_CA_CERT_PATH` | Locate the approved CA certificate | Conditional after OT approval | File path | Blank | `<approved-ca-path>` | Security-sensitive | Historian provider | Certificate validation cannot run |
| `HISTORIAN_TAG_MAP_JSON` | Map approved tags to canonical fields | Conditional after engineering approval | JSON object text | Blank | `<approved-json>` | Yes | Historian provider | Provider cannot map data |
| `HISTORIAN_UNITS_JSON` | Define approved source units | Conditional after engineering approval | JSON object text | Blank | `<approved-json>` | Yes | Historian provider | Unit validation cannot run |
| `HISTORIAN_QUALITY_POLICY` | Select approved quality policy | Conditional after engineering approval | Approved identifier or JSON per future contract | Blank | `<approved-policy>` | Yes | Historian provider | Provider cannot accept source quality |
| `HISTORIAN_NETWORK_ZONE` | Record the approved network zone | Conditional after OT approval | Text | Blank | `<approved-zone>` | Yes | Historian provider | Provider stays unapproved |
| `HISTORIAN_STALE_AFTER_SECONDS` | Set historian freshness threshold | Confirmation | Integer seconds | `300` | `300` | No | Historian provider | Old values must be marked stale |

Do not invent these values. Configuration alone cannot enable the provider.

## 11. SCADA Quality and Alignment

| Name | Purpose | Requirement | Format | Code default | Example | Sensitive | Reader | Failure behavior |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `SCADA_STRICT_QUALITY_VALUES` | List strict accepted source quality values | Confirmation | Comma-separated text | `Good` | `Good` | Yes | SCADA import and alignment services | Other values are not strict evidence |
| `SCADA_CONDITIONAL_QUALITY_VALUES` | List conditionally usable quality values | Confirmation | Comma-separated text | `Other` | `Other` | Yes | SCADA import and alignment services | Values outside both lists become unknown or excluded |
| `SCADA_MIN_HOURLY_COVERAGE` | Set minimum interval overlap coverage | Confirmation | Ratio number | `0.90` | `0.95` | No | SCADA alignment service | Low-coverage hours are degraded |
| `SCADA_MAX_HOURLY_COVERAGE` | Set maximum acceptable overlap coverage | Confirmation | Ratio number | `1.05` | `1.05` | No | SCADA alignment service | Duplicate or overlapping coverage is flagged |
| `SCADA_EXPECTED_REPORTING_START` | Set optional source reporting start | Optional | ISO-8601 timestamp | Blank | `2026-06-01T00:00:00-04:00` | Yes | SCADA import validation | Earlier rows are flagged as out of period |
| `SCADA_EXPECTED_REPORTING_END` | Set optional source reporting end | Optional | ISO-8601 timestamp | Blank | `2026-06-30T23:59:59-04:00` | Yes | SCADA import validation | Later rows are flagged as out of period |

T&TEC and OSI engineering must confirm tag semantics, quality values, units,
and coverage policy.

## 12. Risk and Capacity Policy

Every value in this section is a configurable prototype policy. It requires
control engineering confirmation.

| Name | Purpose | Requirement | Format | Code default | Example | Sensitive | Reader | Failure behavior |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `OPERATING_POLICY_STATUS` | Label policy approval state | Confirmation | Text | `PROTOTYPE_UNCONFIRMED` | `<approved-status>` | No | Risk and capacity services | UI continues to show unconfirmed policy |
| `CAPACITY_RISK_REQUIRED_RESERVE_MW` | Set required reserve | Confirmation | Non-negative MW number | `30.0` | `30` | Operationally sensitive | Risk and capacity services | Changes probability and guidance |
| `CAPACITY_RISK_WATCH_PROBABILITY_THRESHOLD` | Set Watch boundary | Confirmation | Probability 0 through 1 expected | `0.20` | `0.20` | Operationally sensitive | Bad ordering creates misleading status |
| `CAPACITY_RISK_PREPARE_PROBABILITY_THRESHOLD` | Set Prepare boundary | Confirmation | Probability 0 through 1 expected | `0.50` | `0.50` | Operationally sensitive | Bad ordering creates misleading status |
| `CAPACITY_RISK_ADD_GENERATION_PROBABILITY_THRESHOLD` | Set Add Generation boundary | Confirmation | Probability 0 through 1 expected | `0.80` | `0.80` | Operationally sensitive | Bad ordering creates misleading status |
| `FAST_START_UNIT_CAPACITY_MW` | Set legacy fast-start block size | Confirmation | MW number | `15.0` | `15` | Operationally sensitive | Legacy guidance changes |
| `FAST_START_MAX_CAPACITY_MW` | Limit legacy fast-start capacity | Confirmation | MW number | `30.0` | `30` | Operationally sensitive | Legacy guidance changes |
| `FAST_START_LEAD_TIME_MINUTES` | Set legacy fast-start delay | Confirmation | Integer minutes | `20` | `20` | Operationally sensitive | Timing guidance changes |
| `HEAVY_START_MIN_CAPACITY_MW` | Set legacy heavy-start minimum | Confirmation | MW number | `60.0` | `60` | Operationally sensitive | Legacy guidance changes |
| `HEAVY_START_MAX_CAPACITY_MW` | Set legacy heavy-start maximum | Confirmation | MW number | `120.0` | `120` | Operationally sensitive | Legacy guidance changes |
| `HEAVY_START_LEAD_TIME_MINUTES` | Set legacy heavy-start delay | Confirmation | Integer minutes | `60` | `60` | Operationally sensitive | Timing guidance changes |

## 13. Aggregate Capacity Planner

| Name | Purpose | Requirement | Format | Code default | Example | Sensitive | Reader | Failure behavior |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `CAPACITY_PLAN_SMALL_BLOCK_ID` | Set the aggregate small-block identifier | Confirmation | Text | `small-fast-start` | Same as default | Operationally sensitive | Capacity planner | Identifier appears in what-if actions |
| `CAPACITY_PLAN_SMALL_BLOCK_LABEL` | Set the operator-facing label | Confirmation | Text | `Small fast-start set` | Same as default | Operationally sensitive | Capacity planner | Label appears in guidance |
| `CAPACITY_PLAN_SMALL_BLOCK_CAPACITY_MW` | Set one small-block capacity | Confirmation | Positive MW number | `15.0` | `15` | Operationally sensitive | Unconfirmed capacity can make hypothetical plan wrong |
| `CAPACITY_PLAN_SMALL_STARTABLE_COUNT` | Limit available small blocks | Confirmation | Non-negative integer | `3` | `3` | Operationally sensitive | Planner limits proposed count |
| `CAPACITY_PLAN_SMALL_STARTUP_LEAD_MINUTES` | Set small-block startup delay | Confirmation | Integer minutes | `20` | `20` | Operationally sensitive | Block contributes only after this time |
| `CAPACITY_PLAN_SMALL_VERIFICATION_STATUS` | Label small-block evidence | Confirmation | Text | `UNCONFIRMED` | `<approved-status>` | No | Capacity planner and UI | Unconfirmed label remains visible |
| `CAPACITY_PLAN_HEAVY_BLOCKS_MW` | Define heavy aggregate blocks | Conditional after approval | Comma-separated MW values | Blank | `60,90` | Operationally sensitive | Blank suppresses MW-specific heavy guidance |
| `CAPACITY_PLAN_HEAVY_STARTUP_LEAD_MINUTES` | Set heavy-block startup delay | Confirmation | Integer minutes | `60` | `60` | Operationally sensitive | Block contributes only after this time |
| `CAPACITY_PLAN_HEAVY_VERIFICATION_STATUS` | Label heavy-block evidence | Confirmation | Text | `UNCONFIGURED` | `<approved-status>` | No | Capacity planner and UI | Unconfigured label remains visible |
| `CAPACITY_PLAN_CONTEXT_TTL_SECONDS` | Set in-memory what-if context life | Optional | Integer seconds | `900` | `900` | No | Capacity planner | Expired context returns `409` |
| `CAPACITY_PLAN_MAX_CONTEXTS` | Limit in-memory snapshot contexts | Optional | Positive integer | `128` | `128` | No | Capacity planner | Old contexts are evicted |

The planner is advisory. It has no SCADA write path.

## 14. Frontend

| Name | Purpose | Requirement | Format | Default | Example | Sensitive | Reader | Restart | Failure behavior |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `VITE_API_BASE_URL` | Set the backend origin when the Vite proxy is not used | Optional | URL or blank | Blank | `https://<api-host>` | No | `frontend/src/services/api.ts` | Vite restart and production rebuild | Wrong origin causes dashboard request failure |

## 15. Non-Environment Build Configuration

| File | Value | Purpose | Change action |
| --- | --- | --- | --- |
| `frontend/vite.config.ts` | Host `0.0.0.0` | Accept local network bindings | Restart Vite |
| `frontend/vite.config.ts` | Port `5173` | Development frontend port | Restart Vite |
| `frontend/vite.config.ts` | `/api` to `127.0.0.1:8000` | Development API proxy | Restart Vite |
| `frontend/vite.config.ts` | Automatic JSX runtime | React compilation | Rebuild frontend |
| `backend/alembic.ini` | `sqlite:///./wgdss.db` | Alembic fallback URL | Prefer `DATABASE_URL`; review before change |

## 16. Secret Rules

1. Do not commit `.env` or `.env.local`.
2. Do not put credentials in `VITE_*`.
3. Do not log `WEATHER_API_KEY`.
4. Treat database URLs with passwords as secrets.
5. Treat SCADA paths, tag maps, and network-zone details as restricted
   operational data.
6. Pin reviewed model artifacts with
   `FROZEN_DEMAND_MODEL_ARTIFACT_SHA256`.
7. Use an approved secret store before production deployment.
