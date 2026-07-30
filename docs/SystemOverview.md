# System Overview

## 1. Purpose

The T&TEC Weather-Based Generation Decision Support System (WGDSS) helps a
Control Engineer assess demand, weather, generation capacity, reserve, and
operating risk.

WGDSS is an advisory system.

WGDSS separates these functions:

1. Collect and normalize data.
2. Forecast demand.
3. Calculate capacity risk.
4. Generate a suggestion.
5. Present evidence to the operator.
6. Allow the operator to review the suggestion.
7. Leave operational execution to approved T&TEC procedures.

WGDSS does not start or stop generation equipment.

## 2. Intended Users

| User | Use |
| --- | --- |
| Control Engineer | Review current conditions, forecasts, risk, and guidance |
| Generation Operations | Review advisory capacity plans |
| Data Engineer | Import and validate historical SCADA data |
| Machine-learning engineer | Build, validate, export, and audit demand models |
| Application maintainer | Operate and update the frontend and backend |
| OT and OSI engineer | Design a future approved read-only data interface |
| Security team | Approve identity, network, secrets, logging, and incident controls |

The repository does not implement user authentication. These user types are
proposed operating roles.

## 3. Current Functions

### 3.1 Implemented

- Weather observation and forecast normalization.
- Three-source forecast reconciliation.
- Trinidad and Tobago demand-exposure weather aggregation.
- Current and historical dashboard snapshots.
- Hourly SCADA trend-export import.
- Duration-weighted SCADA interval alignment.
- Historical June replay.
- Direct 1-hour through 6-hour demand forecasts.
- Full-day demand display.
- Frozen model artifact loading and inference.
- Forecast uncertainty.
- Capacity risk calculation.
- Advisory capacity plan evaluation.
- Static SCADA snapshot upload and holdout testing.
- Map, weather, demand, risk, guidance, analytics, and SCADA Test views.
- Structured request logging and health reporting.

### 3.2 Demonstration or mock

- `MockGridProvider`.
- Deterministic 2025 demonstration archive.
- June replay as simulated-live data.
- Prototype weather exposure weights.
- Prototype reserve policy.
- Prototype generation block values.
- Map infrastructure markers.

### 3.3 Partially implemented

- PostgreSQL support exists in SQLAlchemy and Alembic configuration.
  A production PostgreSQL deployment is not verified.
- Periodic SCADA file import exists.
  It is not a continuous SCADA stream.
- The `users` table exists.
  Authentication and authorization do not exist.
- Model artifacts can be exported and loaded.
  A production model registry does not exist.
- Central request logging exists.
  Central log collection, metrics, and alerts do not exist.

### 3.4 Proposed

- Approved read-only AspenTech OSI historian adapter.
- Production SCADA data transport.
- Production authentication and role-based access control.
- Production packaging and service management.
- Automated backup and restore.
- Approved model release workflow.
- Approved operator policy and generation roster.

## 4. Data Modes

| Mode | Source | Label | Status |
| --- | --- | --- | --- |
| Mock grid | `MockGridProvider` | Simulated | Demonstration or mock |
| Demo replay | `demo_observations` and `demo_replay_state` | Historical replay or simulated live | Demonstration or mock |
| Historical SCADA replay | Imported trend exports | Historical SCADA replay | Implemented for offline use |
| Batch SCADA export | Stable files in an input directory | Batch SCADA export | Partially implemented |
| Live SCADA Test | Uploaded Excel, CSV, or ZIP snapshot | Experimental simulated live | Implemented for isolated tests |
| Historian | No transport | Disabled | Proposed |

The interface must not label replay or uploaded files as a live SCADA
connection.

## 5. Main Data Sources

### 5.1 Weather

- Open-Meteo Best Match is the primary provider.
- MET Norway provides a forecast comparison source.
- Open-Meteo NOAA Global Forecast System (GFS) provides a second comparison
  source.
- Open-Meteo GFS is the default fallback.
- WeatherAPI.com is an optional fallback. It is disabled by default.
- NASA Global Imagery Browse Services (GIBS) supplies map imagery.
- The National Hurricane Center supplies storm metadata.

### 5.2 Grid and SCADA

- The default runtime grid provider is `MockGridProvider`.
- Historical SCADA input uses CSV or ZIP trend exports.
- The SCADA Test also accepts `.xlsx`.
- A batch provider reads data that the batch ingestion service has stored.
- The historian provider has no transport implementation.

### 5.3 Historical and Model Data

- SQLAlchemy stores normalized observations, snapshots, features, forecasts,
  and audit records.
- Alembic manages the schema.
- Joblib stores the frozen demand model artifact.
- Local experiment sessions store source copies, manifests, weather snapshots,
  and reports outside the main database.

## 6. Main Outputs

- Current weather and weighted weather.
- Current demand.
- Total running available capacity (TRA) context.
- Total available capacity (TA) context.
- Corrected System Spin context.
- Demand forecast and prediction interval.
- Generation need probability.
- Risk reasons and quality warnings.
- Machine-generated advisory suggestion.
- Proposed aggregate capacity starts.
- Before-plan and after-plan risk.
- Historical and holdout model accuracy.

## 7. Decision Boundary

WGDSS calculates and displays evidence.

The Control Engineer makes the operating decision.

The approved T&TEC control process performs the operating action.

WGDSS has no endpoint or provider method that sends a start, stop, setpoint, or
acknowledgement command to SCADA or OSI.

## 8. Current Data Limitation

The current SCADA files are historical exports. They are not a live stream.

The common high-quality history is short. It does not prove seasonal or
production forecast accuracy.

The exported files do not contain confirmed engineering units.

Some quality values use `Other`. T&TEC and OSI engineering must confirm the
meaning of each quality code.

## 9. Success Criteria for Handover

A receiving team must be able to:

1. Install the frontend and backend.
2. Start the application.
3. Verify health.
4. Import a historical SCADA file.
5. Build hourly snapshots.
6. Build forecast features.
7. Run model validation.
8. Export and verify a frozen model.
9. Replay a historical date.
10. Run a SCADA snapshot experiment.
11. Trace a dashboard value to its source.
12. Identify all prototype and unconfirmed policy values.
13. Confirm that no operational command path exists.
