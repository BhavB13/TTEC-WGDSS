# System Architecture

## 1. Scope

This document describes the implemented WGDSS architecture.

The source code is the primary source of truth.

WGDSS uses React, TypeScript, Vite, Leaflet, Chart.js, FastAPI, Pydantic,
SQLAlchemy, Alembic, pandas, NumPy, and scikit-learn.

The system uses a layered provider architecture.

The system is read-only with respect to SCADA and AspenTech OSI.

## 2. Status Summary

| Layer | Status |
| --- | --- |
| React dashboard | Implemented |
| FastAPI API | Implemented |
| Service layer | Implemented |
| Weather providers | Implemented |
| Mock grid provider | Demonstration or mock |
| Historical and batch SCADA import | Implemented for files |
| Live SCADA snapshot experiment | Implemented for isolated files |
| Historian transport | Proposed and disabled |
| PI Data Archive or Asset Framework mapping | Requires confirmation |
| Approved live SCADA staging service | Proposed |
| SQLite database | Implemented for local use |
| PostgreSQL configuration | Partially implemented and not deployment-verified |
| Authentication and authorization | Not implemented |
| Automatic generator control | Not implemented and out of scope |

## 3. System Context

```mermaid
flowchart LR
    Operator["Control Engineer"]
    Maintainer["Application and Data Maintainer"]
    Weather["Weather Services\nOpen-Meteo, MET Norway, NOAA GFS"]
    GIBS["NASA GIBS Map Services"]
    NHC["National Hurricane Center"]
    Files["Historical SCADA Files\nCSV, ZIP, Excel"]
    OSI["Approved OSI/Historian Interface\nProposed"]
    WGDSS["WGDSS\nAdvisory Decision Support"]
    Equipment["Generation and Grid Equipment"]

    Operator -->|"reviews data and suggestions"| WGDSS
    Maintainer -->|"imports files and manages models"| WGDSS
    Weather -->|"observations and forecasts"| WGDSS
    GIBS -->|"map tiles"| WGDSS
    NHC -->|"storm metadata"| WGDSS
    Files -->|"read-only imports"| WGDSS
    OSI -.->|"future read-only telemetry"| WGDSS
    WGDSS -->|"advisory information only"| Operator
    Operator -->|"approved manual operating process"| Equipment
    WGDSS --x|"no control path"| Equipment
```

## 4. Component Architecture

```mermaid
flowchart TB
    subgraph Browser["Browser"]
        Dashboard["Dashboard.tsx"]
        Boundary["ErrorBoundary"]
        APIClient["services/api.ts"]
        Map["WeatherMap and WindFlowLayer"]
        Charts["Chart.js Components"]
    end

    subgraph API["FastAPI Backend"]
        Router["API Routers"]
        DashboardService["DashboardService"]
        WeatherService["WeatherService"]
        GridService["GridService"]
        ReplayService["DemoReplayService"]
        ForecastServices["Forecast and Model Services"]
        RiskEngine["RiskProbabilityEngine"]
        Planner["CapacityPlanningService"]
        ScadaServices["SCADA Import and Alignment Services"]
    end

    subgraph Providers["Provider Layer"]
        OpenMeteo["OpenMeteoProvider"]
        MetNorway["MetNorwayProvider"]
        WeatherAPI["WeatherAPIProvider"]
        MockGrid["MockGridProvider"]
        BatchGrid["BatchScadaGridProvider"]
        ExcelGrid["ExcelSnapshotScadaProvider"]
        Historian["HistorianGridProvider\nDisabled boundary"]
    end

    subgraph Storage["Storage"]
        Database["SQLAlchemy Database"]
        ModelArtifact["Frozen Joblib Model"]
        SessionFiles["Isolated Experiment Sessions"]
    end

    Boundary --> Dashboard
    Dashboard --> Map
    Dashboard --> Charts
    Dashboard --> APIClient
    APIClient --> Router
    Router --> DashboardService
    Router --> ReplayService
    Router --> ScadaServices
    DashboardService --> WeatherService
    DashboardService --> GridService
    DashboardService --> ForecastServices
    DashboardService --> RiskEngine
    DashboardService --> Planner
    WeatherService --> OpenMeteo
    WeatherService --> MetNorway
    WeatherService --> WeatherAPI
    GridService --> MockGrid
    GridService --> BatchGrid
    ScadaServices --> ExcelGrid
    GridService -.-> Historian
    ScadaServices --> Database
    ReplayService --> Database
    ForecastServices --> Database
    ForecastServices --> ModelArtifact
    Planner --> Database
    ScadaServices --> SessionFiles
```

## 5. Data Flow

```mermaid
flowchart LR
    WeatherSources["Weather Providers"]
    GridSource["Selected Grid Provider"]
    ScadaFiles["SCADA Trend Exports"]
    Ingest["Import and Validation"]
    Align["Duration-Weighted Hourly Alignment"]
    Database["Database"]
    Features["As-Of Feature Builder"]
    FrozenModel["Frozen Demand Model"]
    DemandForecast["Demand Forecast and Uncertainty"]
    Risk["Capacity Risk"]
    Suggestion["Advisory Suggestion"]
    Snapshot["Dashboard Snapshot API"]
    Frontend["Control-Room Dashboard"]

    WeatherSources -->|"normalized weather"| Snapshot
    GridSource -->|"current grid state"| Snapshot
    ScadaFiles -->|"immutable raw intervals"| Ingest
    Ingest --> Align
    Ingest --> Database
    Align --> Database
    Database --> Features
    WeatherSources -->|"issued or past-only weather"| Features
    Features --> FrozenModel
    FrozenModel --> DemandForecast
    DemandForecast --> Risk
    GridSource --> Risk
    Risk --> Suggestion
    DemandForecast --> Snapshot
    Risk --> Snapshot
    Suggestion --> Snapshot
    Snapshot --> Frontend
```

## 6. Forecasting Flow

```mermaid
flowchart TB
    subgraph Offline["Controlled Offline Lifecycle"]
        Raw["Immutable Historical Records"]
        Quality["Quality, Unit, Time,\nand Duplicate Checks"]
        Dataset["Versioned Aligned Dataset"]
        Features["Cutoff-Safe Feature Rows"]
        Baselines["Time-Series Baselines"]
        Candidates["Ridge, Tree Models,\nand Similar-Period Blends"]
        Split["Walk-Forward Validation\nand Newest Holdout"]
        Gate{"Candidate beats baseline\non MAE and RMSE?"}
        Package["Frozen Fitted Package\n+1h through +6h"]
        Approval["Formal Approval\nProposed"]
    end

    subgraph Runtime["Runtime Inference Only"]
        AsOf["Current As-Of Boundary"]
        Frozen["Approved Artifact and Hash"]
        Infer["Frozen Transform and Predict"]
        Bounds["Demand and Horizon Uncertainty"]
        NoRefit["Fit or Refit at Runtime: Prohibited"]
    end

    Raw --> Quality
    Quality --> Dataset
    Dataset --> Features
    Features --> Baselines
    Features --> Candidates
    Baselines --> Split
    Candidates --> Split
    Split --> Gate
    Gate -->|ML passes| Package
    Gate -->|ML fails| Package
    Package --> Approval
    Approval -.->|"approved release"| Frozen
    AsOf --> Infer
    Frozen --> Infer
    Infer --> Bounds
```

## 7. Risk and Recommendation Flow

```mermaid
flowchart TB
    Forecast["Demand Forecast"]
    Sigma["Forecast Uncertainty"]
    TRA["Current Valid TRA"]
    TA["Current TA Context"]
    Spin["Corrected System Spin Context"]
    Policy["Configurable Prototype Policy"]
    Probability["Continuous P(TRA - Actual Demand\n< Required Reserve)"]
    Status["Discrete Advisory Status Band"]
    Planner["Aggregate Capacity Planner"]
    BaselineRisk["No-Action Risk"]
    PlanRisk["Hypothetical Post-Plan Risk"]
    Reasons["Reasons, Warnings, and Deadlines"]
    Operator["Control Engineer Review"]
    Manual["Approved Manual Procedure"]
    Equipment["Generation Equipment"]
    Boundary["No WGDSS Control Path"]

    Forecast --> Probability
    Sigma --> Probability
    TRA --> Probability
    Policy --> Probability
    TA --> Reasons
    Spin --> Reasons
    Probability --> Status
    Status --> BaselineRisk
    BaselineRisk --> Planner
    TRA --> Planner
    Policy --> Planner
    Planner --> PlanRisk
    BaselineRisk --> Reasons
    PlanRisk --> Reasons
    Reasons --> Operator
    Operator --> Manual
    Manual --> Equipment
    Planner --> Boundary
```

## 8. Frontend Architecture

The frontend has one main dashboard page.

`frontend/src/pages/Dashboard.tsx` composes these workspaces:

- Operator Overview.
- Grid Operations.
- Weather.
- Demand Forecast.
- Risk.
- Guidance.
- Analytics.
- Live SCADA Test.

`Dashboard.tsx` holds the display mode and selected period in local state. The
snapshot `time_context` section supplies the selected and active dates.

`ErrorBoundary` wraps the dashboard in `main.tsx` so a render fault shows a
stale-data warning rather than an empty page.

`frontend/src/services/api.ts` calls the FastAPI routes.

The frontend does not access the database.

The map also calls Open-Meteo from `frontend/src/services/windField.ts` for the
visual wind field. This call is separate from the backend weather contract.

## 9. Backend Architecture

The backend contains these layers:

1. API routers validate HTTP input and return Pydantic responses.
2. Services coordinate forecasts, risk, replay, imports, and persistence.
3. Providers isolate weather and grid data sources.
4. SQLAlchemy models define persistent records.
5. Alembic migrations define schema changes.
6. Scripts perform supervised imports, builds, audits, and model releases.

The canonical API prefix is `/api/v1`.

The current frontend also uses backward-compatible `/api` aliases for the
dashboard and storm routes.

## 10. Database Architecture

Local development uses:

```text
sqlite:///./wgdss.db
```

The backend includes the PostgreSQL driver and pool configuration.

No production PostgreSQL instance is defined in this repository.

Alembic head:

```text
4e1f2a3b5c84
```

## 11. Model Artifact Architecture

The frozen artifact default path is:

```text
backend/var/models/wgdss-demand-v5.joblib
```

The artifact is not tracked by Git.

The loader can verify a configured SHA-256 hash before deserialization.

Runtime inference does not fit or retrain the model.

## 12. SCADA and OSI Boundary

Implemented data paths read files only.

The `HistorianGridProvider` requires approved configuration. It then still
fails because no transport adapter exists.

This fail-closed behavior prevents configuration alone from creating an
unapproved OT connection.

### 12.1 Implemented and proposed components

| Component | Purpose | Status |
| --- | --- | --- |
| `ScadaImportService` | Parse and audit CSV interval summaries | Implemented |
| `ScadaSnapshotService` | Build duration-weighted hourly snapshots | Implemented |
| `ScadaAlignmentService` | Reconcile aligned demand with source intervals | Implemented |
| `BatchScadaGridProvider` | Return the latest complete imported snapshot | Implemented for approved files |
| `ExcelSnapshotScadaProvider` | Parse an isolated static test source | Implemented for experiment use |
| `HistorianGridProvider` | Define a future read-only provider boundary | Proposed and disabled |
| Live transport adapter | Read an approved SCADA or OSI interface | Not implemented |
| Live staging worker | Validate, deduplicate, and persist live records | Proposed |
| OSI mapping registry | Map approved tags, units, and quality | Partially implemented for five export tags; production map requires confirmation |

### 12.2 Future read-only integration

```mermaid
flowchart LR
    subgraph OT["Utility-Controlled OT or Historian Zone"]
        SCADA["SCADA"]
        Archive["PI Data Archive"]
        AF["PI Asset Framework"]
        SCADA --> Archive
        Archive --> AF
    end

    subgraph Boundary["Approved Read-Only Boundary"]
        Interface["Selected Interface\nRequires Confirmation"]
        Identity["Read-Only Service Identity"]
    end

    subgraph WGDSS["WGDSS Application Zone"]
        Adapter["Historian Adapter\nProposed"]
        Validate["Schema, Time, Unit,\nand Quality Validation"]
        Raw["Immutable Raw Staging"]
        Align["Interval-Aware Alignment"]
        GridProvider["GridProvider Contract"]
        Forecast["Forecast Services"]
        Risk["Risk and Suggestion"]
        Dashboard["Dashboard"]
    end

    Archive --> Interface
    AF --> Interface
    Identity --> Adapter
    Interface --> Adapter
    Adapter --> Validate
    Validate --> Raw
    Raw --> Align
    Align --> GridProvider
    GridProvider --> Forecast
    Forecast --> Risk
    Risk --> Dashboard
    Adapter --x|"no write, command, or acknowledgement"| Interface
```

The selected interface can be PI Web API, an approved PI SQL view, Open
Platform Communications Unified Architecture (OPC UA), a utility-owned
application programming interface (API), a database view, a message queue, or
an approved file export.

No option is approved in this repository.

### 12.3 Integration data states

The integration must preserve:

1. Source observation or interval time.
2. Source availability time when available.
3. WGDSS receive and ingestion time.
4. Raw and normalized quality.
5. Source and normalized unit.
6. Recorded, interpolated, summary, or digital-state mode.
7. Late, revised, and backfill evidence.
8. Source and mapping version.

The dashboard must show freshness and quality.

It must not replace missing live data with replay or mock data.

## 13. Failure Behavior

- Weather providers retry, cache, and fail over.
- Historical replay can use a past-only weather baseline.
- Missing valid TRA makes capacity risk unavailable.
- A missing or invalid frozen artifact makes model inference unavailable.
- SCADA imports retain raw quality and anomaly information.
- Duplicate source hashes prevent repeated imports.
- Experiment uploads use size and file-type limits.
- The dashboard keeps the last successful snapshot after a refresh failure.

## 14. Security Boundary

Implemented controls:

- Restricted Cross-Origin Resource Sharing (CORS) origins.
- Security response headers.
- No-store headers for API responses.
- JSON request logs with request identifiers.
- Environment files excluded from Git.
- Model artifact hash pin option.
- Read-only SCADA and historian design.

Missing controls:

- Authentication.
- Authorization.
- TLS termination.
- Secrets manager.
- Central audit store.
- Production network segmentation.
- Production file malware scanning.
- Production backup and recovery.
