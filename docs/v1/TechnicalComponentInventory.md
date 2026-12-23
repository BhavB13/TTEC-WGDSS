# Technical Component Inventory

## 1. Purpose

This inventory maps each technical component to its source files and operating
contract.

All owners in this document are proposed roles. T&TEC must assign named owners.

## 2. Frontend Components

### 2.1 Application Entry and Dashboard Shell

| Item | Value |
| --- | --- |
| Name | React application and dashboard shell |
| Purpose | Render the control-room interface and compose all workspaces |
| Repository location | `frontend/src/main.tsx`, `frontend/src/pages/Dashboard.tsx`, `frontend/src/index.css` |
| Language | TypeScript, CSS |
| Framework | React 18.3, Vite 6.4, Tailwind CSS 3.4 |
| Version source | `frontend/package.json`, `frontend/package-lock.json` |
| Inputs | Dashboard API responses, user tab and replay actions |
| Outputs | Browser user interface |
| Dependencies | React, API client, map components, chart components |
| Configuration | `VITE_API_BASE_URL` |
| Failure behavior | Show loading, stale-snapshot, or error states |
| Logging | Browser console for unhandled client errors |
| Tests | `frontend/src/pages/Dashboard.test.tsx` |
| Security considerations | No client authentication exists; do not place secrets in Vite variables |
| Status | Implemented |
| Proposed owner | Frontend application team |

### 2.2 Dashboard Error Boundary

| Item | Value |
| --- | --- |
| Name | `ErrorBoundary` |
| Purpose | Contain a render fault instead of unmounting the dashboard |
| Repository location | `frontend/src/components/ErrorBoundary.tsx` |
| Language | TypeScript |
| Framework | React class component |
| Version source | React version in `frontend/package.json` |
| Inputs | Rendered dashboard subtree |
| Outputs | Fallback panel stating displayed values are not current |
| Dependencies | React |
| Configuration | None |
| Failure behavior | Renders the fallback panel and offers a reload |
| Logging | Writes the error and component stack to the browser console |
| Tests | None directly |
| Security considerations | Client state is not an authorization boundary |
| Status | Implemented |
| Proposed owner | Frontend application team |

A previous `DashboardTimeContext` provider at
`frontend/src/context/DashboardTimeContext.tsx` was removed because no
component imported it and `main.tsx` never mounted it. The
`DashboardTimeContext` type in `frontend/src/types/dashboard.ts` is the API
response shape for the snapshot `time_context` section and is unrelated.

### 2.3 Frontend API Client

| Item | Value |
| --- | --- |
| Name | Frontend API client |
| Purpose | Call FastAPI routes and normalize request errors |
| Repository location | `frontend/src/services/api.ts` |
| Language | TypeScript |
| Framework | Browser Fetch API |
| Version source | Browser runtime |
| Inputs | Query options, replay commands, capacity plans, SCADA files |
| Outputs | Typed dashboard, weather, storm, replay, and experiment data |
| Dependencies | `frontend/src/types/` |
| Configuration | `VITE_API_BASE_URL` |
| Failure behavior | Abort after configured request timeout and throw a user-readable error |
| Logging | No structured frontend logging |
| Tests | API behavior is mocked in dashboard and component tests |
| Security considerations | SCADA uploads have no authentication; production must add access control |
| Status | Implemented |
| Proposed owner | Frontend and API integration team |

### 2.4 Weather Map

| Item | Value |
| --- | --- |
| Name | `WeatherMap` |
| Purpose | Show islands, weather imagery, storms, wind, and mock infrastructure |
| Repository location | `frontend/src/components/WeatherMap.tsx`, `WindFlowLayer.tsx`, `frontend/src/data/` |
| Language | TypeScript, CSS |
| Framework | Leaflet 1.9, React-Leaflet 4.2 |
| Version source | `frontend/package.json` |
| Inputs | Weather, forecast, storm, sampling-point, and infrastructure data |
| Outputs | Interactive map |
| Dependencies | NASA GIBS, OpenStreetMap, backend storm API, frontend wind service |
| Configuration | No map API key; external URLs are source constants |
| Failure behavior | Hide or degrade failed overlay layers; retain the base map |
| Logging | Tile and browser errors only |
| Tests | No dedicated map test |
| Security considerations | External tile requests disclose client IP and requested extent |
| Status | Implemented; infrastructure is demonstration data |
| Proposed owner | Frontend geospatial team |

### 2.5 Chart Components

| Item | Value |
| --- | --- |
| Name | Demand, replay, risk, historical, and scenario charts |
| Purpose | Display actual, forecast, uncertainty, generation, weather, and risk series |
| Repository location | `frontend/src/components/*Chart.tsx` |
| Language | TypeScript |
| Framework | Chart.js 4.5, react-chartjs-2 5.3 |
| Version source | `frontend/package.json` |
| Inputs | Typed API response series |
| Outputs | Responsive canvas charts and tooltips |
| Dependencies | Chart.js |
| Configuration | Component props |
| Failure behavior | Show empty states when data is missing |
| Logging | None |
| Tests | `DemandForecastChart.test.tsx`, `ReplayLoadChart.test.tsx`, `ScenarioComparisonChart.test.tsx` |
| Security considerations | Tooltips must not expose file paths or credentials |
| Status | Implemented |
| Proposed owner | Frontend visualization team |

### 2.6 Live SCADA Test Workbench

| Item | Value |
| --- | --- |
| Name | `LiveScadaTest` |
| Purpose | Upload an immutable SCADA snapshot and test frozen-model behavior |
| Repository location | `frontend/src/components/LiveScadaTest.tsx`, `frontend/src/types/liveScadaExperiment.ts` |
| Language | TypeScript |
| Framework | React |
| Version source | `frontend/package.json` |
| Inputs | `.xlsx`, `.csv`, or `.zip` file; weather and holdout options |
| Outputs | Forecast graph, holdout metrics, provenance, warnings, and risk |
| Dependencies | API client and `ReplayLoadChart` |
| Configuration | Backend upload and model configuration |
| Failure behavior | Show API validation error and preserve the existing session |
| Logging | Backend logs requests and processing |
| Tests | `frontend/src/components/LiveScadaTest.test.tsx` |
| Security considerations | Upload access is unauthenticated; production must add scanning and authorization |
| Status | Implemented as an experiment |
| Proposed owner | Forecast engineering and frontend teams |

## 3. Backend Runtime Components

### 3.1 FastAPI Application

| Item | Value |
| --- | --- |
| Name | WGDSS FastAPI application |
| Purpose | Start services, register routes, apply middleware, and expose OpenAPI |
| Repository location | `backend/app/main.py`, `backend/app/api/` |
| Language | Python |
| Framework | FastAPI 0.115 or later, Uvicorn 0.30 or later |
| Version source | `backend/requirements.txt` |
| Inputs | HTTP requests and environment configuration |
| Outputs | JSON API responses |
| Dependencies | Pydantic, services, providers, database |
| Configuration | `backend/app/core/config.py`, `backend/.env` |
| Failure behavior | Log exceptions and return HTTP errors |
| Logging | JSON request logs with `X-Request-ID` |
| Tests | API and service tests in `backend/tests/` |
| Security considerations | No authentication; local CORS only by default |
| Status | Implemented |
| Proposed owner | Backend application team |

### 3.2 Dashboard Aggregation Service

| Item | Value |
| --- | --- |
| Name | `DashboardService` |
| Purpose | Build one consistent dashboard snapshot |
| Repository location | `backend/app/services/dashboard_service.py` |
| Language | Python |
| Framework | FastAPI service layer, Pydantic schemas |
| Version source | Application version `0.1.0` |
| Inputs | Weather, grid, replay, forecast, model, risk, and capacity-plan services |
| Outputs | `DashboardSnapshotResponse` |
| Dependencies | Most backend domain services |
| Configuration | Replay, provider, staleness, model, and policy settings |
| Failure behavior | Return quality warnings or unavailable sections; persist last valid snapshot when enabled |
| Logging | Service and request logs |
| Tests | `backend/tests/test_dashboard_service.py` |
| Security considerations | Snapshot can contain operational context; production must require authorization |
| Status | Implemented |
| Proposed owner | Backend application team |

### 3.3 Weather Service and Providers

| Item | Value |
| --- | --- |
| Name | `WeatherService` and `WeatherProvider` implementations |
| Purpose | Fetch, normalize, cache, reconcile, and fail over weather data |
| Repository location | `backend/app/services/weather_service.py`, `backend/app/providers/*weather*`, `open_meteo_provider.py`, `met_norway_provider.py` |
| Language | Python |
| Framework | requests, asyncio service orchestration |
| Version source | `backend/requirements.txt` |
| Inputs | Latitude, longitude, forecast days |
| Outputs | Normalized current weather and hourly forecasts |
| Dependencies | Open-Meteo, MET Norway, optional WeatherAPI.com |
| Configuration | `OPEN_METEO_*`, `MET_NORWAY_*`, `WEATHER_API_*`, timeout, retry, cache, and quota keys |
| Failure behavior | Retry, use cache, use fallback, or return degraded data |
| Logging | Provider success, failure, retry, and degradation logs |
| Tests | Weather, provider, cache, and replay-provider tests |
| Security considerations | API keys must remain in backend environment files |
| Status | Implemented |
| Proposed owner | Weather data integration team |

### 3.4 Weather Aggregation

| Item | Value |
| --- | --- |
| Name | Trinidad and Tobago weather aggregation |
| Purpose | Apply common prototype demand-exposure weights to all weather fields |
| Repository location | `backend/app/data/temperature_sampling.py`, `temperature_aggregation_service.py` |
| Language | Python |
| Framework | Internal service |
| Version source | Policy constant `PROTOTYPE_DEMAND_EXPOSURE_V1` |
| Inputs | Eleven geographic weather samples |
| Outputs | Weighted weather, coverage, and sample provenance |
| Dependencies | Open-Meteo provider |
| Configuration | Aggregation enabled flag and minimum weight coverage |
| Failure behavior | Retain representative-site weather and report degradation |
| Logging | Warning on aggregate failure |
| Tests | `test_temperature_aggregation.py`, weather service tests |
| Security considerations | Weights are unconfirmed policy and must not be described as official load allocation |
| Status | Implemented; weights require confirmation |
| Proposed owner | Load research and weather teams |

### 3.5 Grid Provider Layer

| Item | Value |
| --- | --- |
| Name | `GridProvider` contract and provider factory |
| Purpose | Isolate the grid source from dashboard logic |
| Repository location | `backend/app/providers/grid_provider.py`, `grid_provider_factory.py` |
| Language | Python |
| Framework | Abstract base class |
| Version source | Application version `0.1.0` |
| Inputs | Provider configuration |
| Outputs | Grid and generation status schemas |
| Dependencies | Mock, batch, or historian provider |
| Configuration | `GRID_PROVIDER` |
| Failure behavior | Reject unsupported or unapproved provider values |
| Logging | Provider health is exposed through the health service |
| Tests | Grid, batch, historian, and provider tests |
| Security considerations | Future providers must remain read-only |
| Status | Implemented provider boundary |
| Proposed owner | Backend and OT integration teams |

### 3.6 Mock Grid Provider

| Item | Value |
| --- | --- |
| Name | `MockGridProvider` |
| Purpose | Supply deterministic demonstration grid and generation values |
| Repository location | `backend/app/providers/mock_grid_provider.py`, `backend/app/data/mock_generation_data.py` |
| Language | Python |
| Framework | Internal provider |
| Version source | Application version `0.1.0` |
| Inputs | Current or replay time |
| Outputs | Simulated grid status and generation units |
| Dependencies | Mock generation data |
| Configuration | `GRID_PROVIDER=mock` |
| Failure behavior | Return deterministic mock data |
| Logging | Provider state |
| Tests | `test_grid_service.py` |
| Security considerations | The UI must label values as simulated |
| Status | Demonstration or mock |
| Proposed owner | Application test team |

### 3.7 Replay Service

| Item | Value |
| --- | --- |
| Name | `DemoReplayService` |
| Purpose | Seed, navigate, and replay the demonstration and June data |
| Repository location | `backend/app/services/demo_replay_service.py`, `backend/app/models/demo_replay.py` |
| Language | Python |
| Framework | SQLAlchemy service |
| Version source | Application version `0.1.0` |
| Inputs | Replay control request and selected date |
| Outputs | Replay cursor, observations, forecasts, and metadata |
| Dependencies | Database, forecast and weather services |
| Configuration | `DEMO_REPLAY_*`, `SCADA_REPLAY_ARCHIVE_PATH` |
| Failure behavior | Use available synthetic data or report missing source coverage |
| Logging | Replay and forecast evaluation logs |
| Tests | `test_demo_replay_service.py`, `test_scada_replay_pipeline.py` |
| Security considerations | Replay must never use a live label |
| Status | Implemented as demonstration and historical replay |
| Proposed owner | Application and training-environment team |

## 4. SCADA and Data Components

### 4.1 SCADA Import and Data Contract

| Item | Value |
| --- | --- |
| Name | SCADA trend-export importer |
| Purpose | Preserve, normalize, validate, hash, and store interval summaries |
| Repository location | `backend/app/services/scada_import_service.py`, `scada_archive_service.py`, `scada_data_contract.py` |
| Language | Python |
| Framework | csv, SQLAlchemy |
| Version source | Application version `0.1.0` |
| Inputs | AspenTech OSI-style CSV or ZIP trend exports |
| Outputs | Import runs and raw measurements |
| Dependencies | Five configured tag definitions and database |
| Configuration | Quality values, expected period, and archive path |
| Failure behavior | Reject malformed files, preserve warnings, and prevent duplicate hashes |
| Logging | Import summaries and validation reports |
| Tests | SCADA import and replay pipeline tests |
| Security considerations | Files can contain operational data; use controlled storage and least privilege |
| Status | Implemented for historical files |
| Proposed owner | SCADA data engineering team |

### 4.2 SCADA Alignment and Snapshot Service

| Item | Value |
| --- | --- |
| Name | SCADA interval alignment |
| Purpose | Convert irregular intervals to civil-hour snapshots without row-number joins |
| Repository location | `scada_alignment_service.py`, `scada_snapshot_service.py`, `scada_replay_validation_service.py` |
| Language | Python |
| Framework | Python standard-library readers and SQLAlchemy |
| Version source | Python 3.12 runtime contract |
| Inputs | Quality-accepted raw intervals |
| Outputs | `scada_grid_snapshots` |
| Dependencies | SCADA data contract |
| Configuration | Minimum and maximum hourly coverage |
| Failure behavior | Mark incomplete hours and retain provenance |
| Logging | Quality, reconciliation, and mismatch reports |
| Tests | Alignment, snapshot, and replay validation tests |
| Security considerations | Preserve source timestamps and prevent future leakage |
| Status | Implemented |
| Proposed owner | SCADA data engineering team |

### 4.3 Batch SCADA Export Path

| Item | Value |
| --- | --- |
| Name | Batch SCADA ingestion and provider |
| Purpose | Process stable periodic files and expose the latest accepted snapshot |
| Repository location | `scada_batch_ingestion_service.py`, `batch_scada_grid_provider.py`, `backend/scripts/run_scada_batch.py` |
| Language | Python |
| Framework | Internal service and SQLAlchemy |
| Version source | Application version `0.1.0` |
| Inputs | Stable files in an inbox directory |
| Outputs | Import watermark, snapshots, frozen forecast cohort |
| Dependencies | SCADA import, alignment, feature, and frozen-model services |
| Configuration | `SCADA_BATCH_INPUT_DIR`, state path, stable seconds |
| Failure behavior | Keep separate complete-data and forecast watermarks; retry failed issues |
| Logging | Batch state and failure logs |
| Tests | `test_scada_batch_ingestion_service.py`, `test_batch_scada_grid_provider.py` |
| Security considerations | This path is file-based and must not be called live SCADA |
| Status | Partially implemented |
| Proposed owner | Data operations team |

### 4.4 Excel Snapshot SCADA Provider

| Item | Value |
| --- | --- |
| Name | `ExcelSnapshotScadaProvider` |
| Purpose | Read one immutable Excel, CSV, or ZIP snapshot for an isolated test |
| Repository location | `backend/app/providers/excel_snapshot_scada_provider.py` |
| Language | Python |
| Framework | openpyxl, csv |
| Version source | openpyxl 3.1 or later |
| Inputs | `.xlsx`, `.csv`, or `.zip` source |
| Outputs | Raw records, cleaned records, hourly series, quality report |
| Dependencies | SCADA tag definitions and validation |
| Configuration | Upload path and size limit |
| Failure behavior | Reject changing, malformed, empty, or unsupported sources |
| Logging | Experiment service logs and report |
| Tests | `test_excel_snapshot_scada_provider.py` |
| Security considerations | Workbook formulas are read as values; production must add malware scanning |
| Status | Implemented as an experiment |
| Proposed owner | Forecast validation team |

### 4.5 Historian Provider Boundary

| Item | Value |
| --- | --- |
| Name | `HistorianGridProvider` |
| Purpose | Define a fail-closed boundary for a future read-only historian adapter |
| Repository location | `backend/app/providers/historian_grid_provider.py` |
| Language | Python |
| Framework | `GridProvider` |
| Version source | Application version `0.1.0` |
| Inputs | Approved future endpoint, identity, certificate, tag, unit, quality, and network configuration |
| Outputs | None in the current implementation |
| Dependencies | Future approved transport |
| Configuration | `HISTORIAN_*` |
| Failure behavior | Always fail closed because no transport exists |
| Logging | Provider health |
| Tests | `test_historian_grid_provider.py` |
| Security considerations | Must remain read-only and inside an approved OT boundary |
| Status | Proposed |
| Proposed owner | OT and OSI integration team |

## 5. Forecast and Decision Components

### 5.1 Forecast Dataset Service

| Item | Value |
| --- | --- |
| Name | `ForecastDatasetService` and as-of feature service |
| Purpose | Build leakage-safe direct-horizon training and inference features |
| Repository location | `forecast_dataset_service.py`, `as_of_forecast_feature_service.py`, `forecast_calendar_service.py` |
| Language | Python |
| Framework | SQLAlchemy and Python standard-library readers |
| Version source | Application dependencies |
| Inputs | Hourly SCADA snapshots and issued or past-only weather |
| Outputs | `forecast_training_rows` and immutable inference rows |
| Dependencies | SCADA snapshots, weather, calendar rules |
| Configuration | Training dates, holidays, quality policy |
| Failure behavior | Exclude rows that are incomplete or unavailable at issue time |
| Logging | Dataset counts and quality diagnostics |
| Tests | Forecast dataset, calendar, and as-of feature tests |
| Security considerations | Must not use future actual demand, weather, TA, TRA, or spin |
| Status | Implemented |
| Proposed owner | Forecast engineering team |

### 5.2 Demand Forecast Model Service

| Item | Value |
| --- | --- |
| Name | `DemandForecastModelService` |
| Purpose | Compare baselines and machine-learning candidates by horizon |
| Repository location | `backend/app/services/demand_forecast_model_service.py`, `demand_forecast_baselines.py` |
| Language | Python |
| Framework | scikit-learn, NumPy |
| Version source | scikit-learn 1.5 or later |
| Inputs | Chronological forecast training rows |
| Outputs | Forecasts, uncertainty, metrics, candidate evidence, and selected model |
| Dependencies | Ridge, HistGradientBoosting, RandomForest, ExtraTrees, and similar-period services |
| Configuration | Training period and holiday dates |
| Failure behavior | Use the selected baseline when ML does not pass the baseline gate |
| Logging | Model evaluation summaries |
| Tests | Demand forecast, dataset, refresh, and integrity tests |
| Security considerations | Joblib is unsafe for untrusted artifacts; load only reviewed files |
| Status | Implemented |
| Proposed owner | Forecast engineering and model risk teams |

### 5.3 Frozen Model Artifact and Inference

| Item | Value |
| --- | --- |
| Name | Frozen model export and inference |
| Purpose | Separate supervised model release from runtime prediction |
| Repository location | `frozen_model_artifact_service.py`, `frozen_snapshot_model_service.py`, export script |
| Language | Python |
| Framework | joblib, scikit-learn |
| Version source | Artifact metadata and application dependencies |
| Inputs | Reviewed training rows or immutable inference rows |
| Outputs | Versioned artifact or 1h through 6h forecasts |
| Dependencies | Model service and feature schema |
| Configuration | Artifact path and optional SHA-256 pin |
| Failure behavior | Fail closed on missing, invalid, incompatible, or hash-mismatched artifact |
| Logging | Artifact preload and inference status |
| Tests | Frozen artifact and frozen snapshot tests |
| Security considerations | Verify hash before deserialization |
| Status | Implemented |
| Proposed owner | Model release team |

### 5.4 Risk Probability Engine

| Item | Value |
| --- | --- |
| Name | `RiskProbabilityEngine` |
| Purpose | Estimate the probability that reserve falls below the configured target |
| Repository location | `backend/app/services/risk_probability_engine.py` |
| Language | Python |
| Framework | Python statistics and math |
| Version source | Engine constant `capacity-risk-v5.0` |
| Inputs | Demand forecast, uncertainty, current TRA, TA, spin context, and policy |
| Outputs | Generation need probability, status, horizons, drivers, and deadlines |
| Dependencies | Operating policy configuration |
| Configuration | `CAPACITY_RISK_*`, `FAST_START_*`, `HEAVY_START_*` |
| Failure behavior | Return `DATA UNAVAILABLE` for invalid demand, uncertainty, or TRA |
| Logging | Included through dashboard processing |
| Tests | `test_risk_probability_engine.py` |
| Security considerations | Policy values are unconfirmed; do not use them as approved operating limits |
| Status | Implemented with prototype policy |
| Proposed owner | Control Engineering and model risk teams |

### 5.5 Recommendation and Capacity Planner

| Item | Value |
| --- | --- |
| Name | Recommendation engine and `CapacityPlanningService` |
| Purpose | Convert risk evidence into advisory text and hypothetical start blocks |
| Repository location | `recommendation_engine.py`, `capacity_planning_service.py`, capacity-plan API |
| Language | Python |
| Framework | Internal services and Pydantic |
| Version source | Application version `0.1.0` |
| Inputs | Risk profile, current TRA, configured block roster, and operator what-if request |
| Outputs | Baseline suggestion, proposed starts, deadlines, post-plan risk, and warnings |
| Dependencies | Risk engine and in-memory plan contexts |
| Configuration | `CAPACITY_PLAN_*` |
| Failure behavior | Suppress unconfigured heavy-block MW advice and expire old contexts |
| Logging | API request and service logs |
| Tests | Recommendation, capacity-planning, and capacity-plan API tests |
| Security considerations | Advisory only; no command endpoint exists |
| Status | Implemented with unconfirmed policy |
| Proposed owner | Control Engineering and backend teams |

## 6. Storage, Operations, and Assurance

### 6.1 SQLAlchemy and Alembic

| Item | Value |
| --- | --- |
| Name | Database layer |
| Purpose | Persist observations, imports, snapshots, features, forecasts, replay, and audit metadata |
| Repository location | `backend/app/models/`, `backend/app/database/`, `backend/alembic/` |
| Language | Python, SQL generated by SQLAlchemy |
| Framework | SQLAlchemy 2, Alembic 1.13 or later |
| Version source | `backend/requirements.txt` |
| Inputs | Service records |
| Outputs | Persistent relational data |
| Dependencies | SQLite locally or configured PostgreSQL |
| Configuration | `DATABASE_URL`, pool keys, auto-create flag |
| Failure behavior | Health becomes degraded; database operations raise SQLAlchemy errors |
| Logging | SQL only when `DB_ECHO=true`; migration logs |
| Tests | Model service tests and CI migration check |
| Security considerations | Do not enable SQL echo with sensitive production data |
| Status | SQLite implemented; PostgreSQL not deployment-verified |
| Proposed owner | Database and platform teams |

### 6.2 Health and Logging

| Item | Value |
| --- | --- |
| Name | Health and structured logging |
| Purpose | Report dependency status and trace HTTP requests |
| Repository location | `backend/app/api/health.py`, `backend/app/core/logging_config.py`, `backend/app/main.py` |
| Language | Python |
| Framework | FastAPI middleware and Python logging |
| Version source | Application version `0.1.0` |
| Inputs | Request metadata and provider state |
| Outputs | JSON logs, `X-Request-ID`, and health response |
| Dependencies | Database and provider health registry |
| Configuration | `LOG_LEVEL`, `LOG_JSON` |
| Failure behavior | Report degraded database or provider state |
| Logging | Standard output |
| Tests | `test_health.py` and API tests |
| Security considerations | Central collection, retention, redaction, and access control are missing |
| Status | Partially implemented |
| Proposed owner | Site reliability and backend teams |

### 6.3 Scripts and Launcher

| Item | Value |
| --- | --- |
| Name | Supervised scripts and Windows launcher |
| Purpose | Start WGDSS and run data, model, replay, and audit workflows |
| Repository location | `scripts/Start-WGDSS.ps1`, `START_WGDSS.cmd`, `backend/scripts/` |
| Language | PowerShell, Windows command script, Python |
| Framework | Python modules, npm, Alembic, Uvicorn |
| Version source | Runtime dependencies |
| Inputs | Command arguments, files, and environment configuration |
| Outputs | Running services, imported rows, artifacts, reports, and audit output |
| Dependencies | Python, Node.js, database |
| Configuration | Environment file and command options |
| Failure behavior | Exit non-zero or raise a clear error |
| Logging | Console output and backend JSON logs |
| Tests | Script internals are covered through service tests; no launcher automation test |
| Security considerations | Run scripts with least privilege; do not pass secrets on shared command lines |
| Status | Implemented for local and supervised use |
| Proposed owner | Application operations team |

### 6.4 Continuous Integration

| Item | Value |
| --- | --- |
| Name | GitHub Actions continuous integration |
| Purpose | Validate backend, migrations, frontend tests, and frontend build |
| Repository location | `.github/workflows/ci.yml` |
| Language | YAML |
| Framework | GitHub Actions |
| Version source | Action references in workflow |
| Inputs | Pushes to `main` and `codex/**`; pull requests |
| Outputs | Backend and frontend job results |
| Dependencies | Ubuntu, Python 3.12, Node.js 22 |
| Configuration | Workflow file |
| Failure behavior | Block a successful CI result |
| Logging | GitHub Actions logs |
| Tests | 227 backend tests and 13 frontend tests as of 2026-07-29 |
| Security considerations | No secret-consuming CI step exists |
| Status | Implemented |
| Proposed owner | Platform and application teams |

### 6.5 Authentication and User Records

| Item | Value |
| --- | --- |
| Name | User table |
| Purpose | Store future user identity fields |
| Repository location | `backend/app/models/users.py` |
| Language | Python |
| Framework | SQLAlchemy |
| Version source | SQLAlchemy dependency |
| Inputs | No active application flow |
| Outputs | No active application flow |
| Dependencies | Database |
| Configuration | None |
| Failure behavior | Not applicable |
| Logging | None |
| Tests | No authentication test |
| Security considerations | Password hashing, login, sessions, tokens, and role checks are not implemented |
| Status | Partially implemented data model only |
| Proposed owner | Identity and security teams |
