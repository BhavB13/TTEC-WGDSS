# Database Design

## 1. Purpose

This document describes the SQLAlchemy schema and Alembic migration chain in
the current repository.

## 2. Technology

| Item | Implementation |
| --- | --- |
| Object-relational mapper | SQLAlchemy 2 |
| Migration tool | Alembic |
| Local database | SQLite |
| Target database support | PostgreSQL through `psycopg2-binary` |
| Session style | Synchronous SQLAlchemy session |
| Connection validation | `pool_pre_ping=True` |

PostgreSQL deployment is not verified.

## 3. Connection Process

`backend/app/database/engine.py` reads `DATABASE_URL`.

SQLite receives:

```python
{"check_same_thread": False}
```

Non-SQLite engines receive:

- `pool_size`
- `max_overflow`
- `pool_recycle`

`backend/app/database/session.py` creates `SessionLocal`.

The session disables autocommit and autoflush. It keeps loaded attributes after
commit.

Local default:

```text
DATABASE_URL=sqlite:///./wgdss.db
```

PostgreSQL pattern:

```text
DATABASE_URL=postgresql+psycopg2://<user>:<password>@<host>:<port>/<database>
```

Run relative SQLite commands from `backend`.

## 4. Schema Management

Migration directory:

```text
backend/alembic/versions
```

Current migration head:

```text
4e1f2a3b5c84
```

Apply and check:

```powershell
cd backend
.\venv\Scripts\python.exe -m alembic upgrade head
.\venv\Scripts\python.exe -m alembic check
```

`DATABASE_AUTO_CREATE=true` creates missing tables during startup. It does not
apply data migrations or controlled schema changes.

## 5. Entity-Relationship Diagram

Solid relationships below are database foreign keys.

`snapshot_id` links are logical application links. They are not foreign keys.

```mermaid
erDiagram
    SCADA_ARCHIVE_IMPORT_RUNS ||--o{ SCADA_IMPORT_RUNS : "archive_import_run_id"
    SCADA_IMPORT_RUNS ||--o{ SCADA_RAW_MEASUREMENTS : "import_run_id"

    WEATHER_OBSERVATIONS }o..o{ GRID_DATA : "logical snapshot_id"
    GRID_DATA }o..o{ GENERATION_UNITS : "logical snapshot_id"
    GRID_DATA }o..o{ PROBABILITY_RESULTS : "logical snapshot_id"

    SCADA_GRID_SNAPSHOTS ||..o{ FORECAST_TRAINING_ROWS : "time-aligned source"
    FORECAST_TRAINING_ROWS ||..o{ DEMAND_FORECAST_RESULTS : "model input"
    FORECAST_TRAINING_ROWS ||..o{ SCADA_REPLAY_FORECAST_RESULTS : "cursor-safe input"

    CALIBRATION_IMPORT_RUNS ||..o{ CALIBRATION_SCENARIO_PROFILES : "source archive"
    CALIBRATION_IMPORT_RUNS ||..o{ SCADA_TEMPERATURE_SAMPLES : "source archive"
```

## 6. Table Inventory

| Table | Purpose | Model file |
| --- | --- | --- |
| `calibration_import_runs` | Audit calibration imports | `models/calibration.py` |
| `calibration_scenario_profiles` | Store scenario demand and spin curves | `models/calibration.py` |
| `scada_temperature_samples` | Store calibration SCADA temperature | `models/calibration.py` |
| `weather_observations` | Store normalized observed weather | `models/weather.py` |
| `forecasts` | Store normalized weather forecasts | `models/forecast.py` |
| `grid_data` | Store dashboard grid snapshots | `models/grid_data.py` |
| `generation_units` | Store provider generation-unit rows | `models/generation.py` |
| `probability_results` | Store compatibility probability results | `models/probability_results.py` |
| `recommendations` | Store recommendation records | `models/recommendation.py` |
| `historical_analysis` | Store named analysis payloads | `models/historical_analysis.py` |
| `users` | Store future identity records | `models/users.py` |
| `demo_observations` | Store deterministic replay observations | `models/demo_replay.py` |
| `demo_replay_state` | Store one replay cursor | `models/demo_replay.py` |
| `scada_archive_import_runs` | Audit source archives | `models/scada.py` |
| `scada_import_runs` | Audit source members | `models/scada.py` |
| `scada_raw_measurements` | Preserve imported interval summaries | `models/scada.py` |
| `scada_grid_snapshots` | Store time-aligned hourly snapshots | `models/scada.py` |
| `forecast_training_rows` | Store leakage-safe direct-horizon rows | `models/demand_forecast.py` |
| `demand_forecast_results` | Store general model output and validation | `models/demand_forecast.py` |
| `scada_replay_forecast_results` | Store exact-cursor replay forecasts | `models/demand_forecast.py` |

No general application audit-event table exists.

Import-run tables provide source-ingestion audit records.

## 7. Calibration Tables

### 7.1 `calibration_import_runs`

| Field | Type | Null | Note |
| --- | --- | --- | --- |
| `id` | Integer | No | Primary key |
| `source_archive` | String(255) | No | Indexed |
| `source_filename` | String(255) | No | Source name |
| `source_hash` | String(64) | Yes | Unique index |
| `import_status` | String(32) | No | Default `IMPORTED` |
| `summary` | Text | No | Default empty |
| `imported_at` | DateTime(timezone) | No | Indexed |

### 7.2 `calibration_scenario_profiles`

| Field group | Type | Null |
| --- | --- | --- |
| `id` | Integer primary key | No |
| `scenario_key`, `scenario_label`, `operating_regime` | String | No |
| `source_archive`, `source_workbook`, `source_sheet` | String(255) | No |
| `hour_of_day` | Integer | No |
| `demand_mw`, `spin_mw` | Float | No |
| `temperature_c` | Float | Yes |
| `quality_status` | String(32) | No |
| `created_at` | DateTime(timezone) | No |

Indexes:

- `scenario_key`
- `(scenario_key, hour_of_day)`
- `(source_archive, source_workbook)`

No unique constraint prevents two rows for the same scenario and hour.

### 7.3 `scada_temperature_samples`

| Field group | Type | Null |
| --- | --- | --- |
| `id` | Integer primary key | No |
| `scenario_key` | String(32) | No |
| `source_archive`, `source_workbook`, `source_sheet`, `measurement_name` | String(255) | No |
| `pen_index` | Integer | No |
| `sample_timestamp`, `start_time`, `end_time`, `min_time`, `max_time` | DateTime(timezone) | No |
| `min_value_c`, `max_value_c`, `avg_value_c` | Float | No |
| `quality_status` | String(32) | No |
| `created_at` | DateTime(timezone) | No |

Indexes:

- `sample_timestamp`
- `scenario_key`
- `quality_status`
- `(source_archive, source_workbook)`

## 8. Weather Tables

### 8.1 `weather_observations`

| Field | Type | Null | Note |
| --- | --- | --- | --- |
| `id` | Integer | No | Primary key |
| `snapshot_id` | String(36) | Yes | Indexed logical link |
| `timestamp` | DateTime(timezone) | No | Indexed |
| `temperature_c` | Float | No | Normalized weather |
| `humidity_percent` | Float | No | Normalized weather |
| `wind_speed_kph` | Float | No | Database uses `kph` spelling |
| `wind_direction_deg` | Float | Yes | Optional |
| `pressure_hpa` | Float | Yes | Optional |
| `precipitation_mm` | Float | Yes | Optional |
| `rainfall_mm_hr` | Float | No | Default 0 |
| `cloud_cover_percent` | Float | No | Default 0 |
| `weather_condition` | String(100) | No | Default `Unknown` |
| `heat_index_c` | Float | No | Default 0 |
| `rain_severity` | String(25) | No | Default `DRY` |
| `provider_name` | String(100) | No | Source |
| `created_at` | DateTime(timezone) | No | Insert time |

Indexes:

- `snapshot_id`
- `timestamp`
- `(provider_name, created_at)`

### 8.2 `forecasts`

| Field | Type | Null | Note |
| --- | --- | --- | --- |
| `id` | Integer | No | Primary key |
| `forecast_timestamp` | DateTime(timezone) | No | Indexed |
| `temperature_c` | Float | No | Forecast |
| `humidity_percent` | Integer | No | Forecast |
| `rainfall_mm_hr` | Float | No | Default 0 |
| `cloud_cover_percent` | Float | No | Default 0 |
| `wind_speed_kph` | Float | No | Forecast |
| `wind_direction_deg` | Integer | No | Forecast |
| `precipitation_probability_percent` | Integer | No | Forecast |
| `precipitation_mm` | Float | Yes | Optional |
| `weather_condition` | String(100) | No | Default `Unknown` |
| `heat_index_c` | Float | No | Default 0 |
| `rain_severity` | String(25) | No | Default `DRY` |
| `confidence_score` | Float | No | Normalized confidence |
| `provider_name` | String(100) | No | Source |
| `created_at` | DateTime(timezone) | No | Insert time |

Indexes:

- `forecast_timestamp`
- `(forecast_timestamp, provider_name)`

## 9. Grid and Recommendation Tables

### 9.1 `grid_data`

| Field | Type | Null | Note |
| --- | --- | --- | --- |
| `id` | Integer | No | Primary key |
| `snapshot_id` | String(36) | Yes | Indexed logical link |
| `timestamp` | DateTime(timezone) | No | Indexed |
| `current_demand_mw` | Float | No | Provider value |
| `current_generation_mw` | Float | No | Provider TRA interpretation |
| `total_available_capacity_mw` | Float | No | Provider TA interpretation |
| `reserve_margin_percent` | Float | No | Derived value |
| `spinning_reserve_mw` | Float | Yes | Corrected System Spin when present |
| `spinning_reserve_source` | String(100) | Yes | Source evidence |
| `grid_status` | String(25) | No | Status |
| `demand_period` | String(25) | No | Period label |
| `source_provider` | String(100) | No | Provider |
| `received_at` | DateTime(timezone) | Yes | Receive time |
| `quality_status` | String(16) | No | Default `GOOD` |
| `created_at` | DateTime(timezone) | No | Insert time |

Indexes:

- `snapshot_id`
- `timestamp`
- `source_provider`

The metadata contains both an implicit and explicit timestamp index. Review
this duplicate index definition before production tuning.

### 9.2 `generation_units`

| Field group | Type | Null |
| --- | --- | --- |
| `id` | Integer primary key | No |
| `snapshot_id` | String(36) | Yes |
| `station_name`, `unit_name` | String(50) | No |
| `fuel_type`, `status` | String(25) | No |
| `available_capacity_mw`, `current_output_mw` | Float | No |
| `is_dispatchable` | Boolean | No |
| `observed_at` | DateTime(timezone) | Yes |
| `quality_status` | String(16) | No |
| `source_tag` | String(255) | Yes |
| `last_updated`, `created_at` | DateTime(timezone) | No |

Indexes:

- `snapshot_id`
- `status`
- `(station_name, unit_name)`

No foreign key links `snapshot_id` to `grid_data`.

### 9.3 `probability_results`

| Field group | Type | Null |
| --- | --- | --- |
| `id` | Integer primary key | No |
| `snapshot_id` | String(36) | Yes |
| `probability_score`, `forecast_demand_30m`, `forecast_demand_60m` | Float | No |
| `risk_level` | String(16) | No |
| `recommendation` | String(64) | No |
| `factors` | Text | No |
| `engine_version` | String(32) | No |
| `weather_observed_at`, `grid_observed_at` | DateTime(timezone) | Yes |
| `weather_source`, `grid_source` | String(100) | Yes |
| `input_quality_status` | String(16) | No |
| `calibration_scenario` | String(128) | Yes |
| `created_at` | DateTime(timezone) | No |

Indexes:

- `snapshot_id`
- `risk_level`
- `created_at`

### 9.4 `recommendations`

| Field | Type | Null |
| --- | --- | --- |
| `id` | Integer primary key | No |
| `probability_score` | Float | No |
| `risk_level` | String(16) | No |
| `forecast_demand_30m`, `forecast_demand_60m` | Float | No |
| `recommendation` | String(25) | No |
| `reason`, `factors` | Text | No |
| `created_at` | DateTime(timezone) | No |

Indexes:

- `recommendation`
- `created_at`

### 9.5 `historical_analysis`

Fields:

- `id`: Integer primary key.
- `analysis_name`: String(150), not null, indexed.
- `analysis_period`: String(75), not null.
- `summary`: Text, not null.
- `payload`: Text, not null.
- `created_at`: DateTime(timezone), not null, indexed.

## 10. Replay Tables

### 10.1 `demo_observations`

`timestamp` is unique and indexed.

Fields are:

- `id`: Integer primary key.
- `timestamp`: DateTime(timezone), not null, unique, indexed.
- `demand_mw`: Float, not null.
- `generation_mw`: Float, not null.
- `spinning_reserve_mw`: Float, not null.
- `available_capacity_mw`: Float, not null.
- `online_capacity_mw`: Float, not null.
- `temperature_c`: Float, not null.
- `humidity_percent`: Float, not null.
- `rainfall_mm_hr`: Float, not null.
- `cloud_cover_percent`: Float, not null.
- `wind_speed_kmh`: Float, not null.
- `wind_direction_deg`: Float, not null.
- `pressure_hpa`: Float, not null.
- `quality_status`: String(24), not null, default `GOOD`.
- `source`: String(100), not null.
- `created_at`: DateTime(timezone), not null.

### 10.2 `demo_replay_state`

| Field | Type | Null | Default |
| --- | --- | --- | --- |
| `id` | Integer primary key | No | `1` |
| `dataset_start`, `dataset_end` | DateTime(timezone) | No | None |
| `replay_start`, `replay_end`, `cursor_at` | DateTime(timezone) | No | None |
| `is_playing` | Boolean | No | `false` |
| `step_minutes` | Integer | No | `60` |
| `speed_multiplier` | Float | No | `3600` |
| `last_wallclock_at` | DateTime(timezone) | Yes | None |
| `clock_aligned` | Boolean | No | `false` |
| `updated_at` | DateTime(timezone) | No | Database time |

The model assumes one application replay-state row. The database does not add
a check constraint that limits the table to one row.

## 11. SCADA Import and Alignment Tables

### 11.1 `scada_archive_import_runs`

Fields:

- `id`: Integer primary key.
- `source_filename`: String(255), not null.
- `source_path`: String(500), not null.
- `source_hash`: String(64), not null, unique, indexed.
- `file_count`: Integer, not null, default 0.
- `source_row_count`: Integer, not null, default 0.
- `normalized_row_count`: Integer, not null, default 0.
- `duplicate_row_count`: Integer, not null, default 0.
- `out_of_period_row_count`: Integer, not null, default 0.
- `import_status`: String(32), not null, default `PENDING`.
- `data_start_at`, `data_end_at`: DateTime(timezone), nullable.
- `validation_report`: Text, not null, default `{}`.
- `imported_at`: DateTime(timezone), not null, indexed.

### 11.2 `scada_import_runs`

Fields:

- `id`: Integer primary key.
- `archive_import_run_id`: Integer, nullable foreign key to
  `scada_archive_import_runs.id`.
- `source_filename`: String(255), not null.
- `source_path`: String(500), not null.
- `source_hash`: String(64), not null, unique, indexed.
- `row_count`: Integer, not null, default 0.
- `import_status`: String(32), not null, default `IMPORTED`.
- `summary`: Text, not null.
- `quality_report`: Text, not null, default `{}`.
- `imported_at`: DateTime(timezone), not null, indexed.

The archive foreign key uses `ON DELETE SET NULL`.

### 11.3 `scada_raw_measurements`

| Field group | Type | Null |
| --- | --- | --- |
| `id` | Integer primary key | No |
| `import_run_id` | Integer foreign key | No |
| `pen_index` | Integer | No |
| `tag_name` | String(255) | No |
| `source_tag_raw` | String(255) | Yes |
| `canonical_variable` | String(128) | Yes |
| `start_time` | DateTime(timezone) | No |
| `end_time`, `min_time`, `max_time` | DateTime(timezone) | Yes |
| `min_value`, `max_value` | Float | Yes |
| `avg_value` | Float | No |
| `quality` | String(64) | No |
| `normalized_quality` | String(32) | No |
| `source_system` | String(128) | No |
| `source_provider`, `source_timezone` | String(64) | No |
| `interval_seconds` | Integer | Yes |
| `engineering_unit` | String(32) | Yes |
| `aggregation` | String(32) | No |
| `anomaly_flags` | Text | No |
| `record_hash` | String(64) | Yes |
| `source_metadata` | Text | No |
| `source_filename` | String(255) | No |
| `created_at` | DateTime(timezone) | No |

Constraints and indexes:

- `import_run_id` references `scada_import_runs.id`.
- Delete of an import run cascades to raw rows.
- `record_hash` has a unique index.
- Indexes cover import run, raw quality, normalized quality, and
  `(tag_name, start_time)`.

The importer uses `Avg Value` as the interval value.

### 11.4 `scada_grid_snapshots`

| Field | Type | Null | Note |
| --- | --- | --- | --- |
| `id` | Integer | No | Primary key |
| `timestamp` | DateTime(timezone) | No | Unique and indexed |
| `available_at` | DateTime(timezone) | Yes | Indexed |
| `current_demand_mw` | Float | Yes | Aligned source |
| `temperature_c` | Float | Yes | Aligned source |
| `spinning_reserve_mw` | Float | Yes | Corrected System Spin |
| `available_capacity_mw` | Float | Yes | TA |
| `online_capacity_mw` | Float | Yes | TRA |
| `reserve_margin_mw` | Float | Yes | Derived |
| `reserve_margin_percent` | Float | Yes | Derived |
| `online_spare_mw` | Float | Yes | Derived |
| `quality_status` | String(32) | No | Indexed |
| `missing_fields` | Text | No | Serialized list |
| `coverage_percent` | Float | No | Default 0 |
| `quality_notes` | Text | No | Default empty |
| `resampling_method` | String(64) | No | Default `interval_overlap_hourly` |
| `source` | String(500) | No | Provenance |
| `field_provenance` | Text | No | Serialized object |
| `anomaly_flags` | Text | No | Serialized list |
| `formula_version` | String(64) | No | Default `wgdss-headroom-v1` |
| `created_at` | DateTime(timezone) | No | Insert time |

The service aligns intervals by timestamp overlap. It does not join by source
row number.

## 12. Forecast Tables

### 12.1 `forecast_training_rows`

Primary and timing fields:

- `id`: Integer primary key.
- `feature_timestamp`, `target_timestamp`: DateTime(timezone), not null,
  indexed.
- `feature_observation_time`, `feature_available_at`,
  `target_observation_time`, `target_available_at`: DateTime(timezone),
  nullable.
- `horizon_hours`: Integer, not null, indexed.
- `target_demand_mw`, `current_demand_mw`: Float, not null.

Demand-history Float fields, all nullable:

- `lag_1h_demand_mw`
- `lag_2h_demand_mw`
- `lag_3h_demand_mw`
- `lag_6h_demand_mw`
- `lag_24h_demand_mw`
- `lag_48h_demand_mw`
- `lag_168h_demand_mw`
- `target_lag_24h_demand_mw`
- `target_lag_48h_demand_mw`
- `target_lag_168h_demand_mw`
- `rolling_3h_demand_mw`
- `rolling_6h_demand_mw`
- `rolling_12h_demand_mw`
- `rolling_24h_demand_mw`
- `rolling_168h_demand_mw`
- `same_hour_7d_average_mw`
- `target_same_hour_7d_average_mw`
- `demand_volatility_6h_mw`
- `demand_rate_1h_mw`
- `demand_rate_3h_mw`
- `demand_rate_6h_mw`

Grid-context Float fields, all nullable:

- `spinning_reserve_mw`
- `available_capacity_mw`
- `online_capacity_mw`
- `reserve_margin_mw`
- `online_spare_mw`
- `spinning_reserve_lag_1h_mw`
- `available_capacity_lag_1h_mw`
- `online_capacity_lag_1h_mw`
- `spinning_reserve_rate_1h_mw`
- `available_capacity_rate_1h_mw`
- `online_capacity_rate_1h_mw`

Calendar fields:

- `hour_of_day`: Integer, not null.
- `day_of_week`: Integer, not null.

Observed-weather Float fields, all nullable:

- `temperature_c`
- `scada_temperature_c`
- `temperature_lag_1h_c`
- `rolling_3h_temperature_c`
- `temperature_rate_1h_c`
- `humidity_percent`
- `rainfall_mm_hr`
- `cloud_cover_percent`
- `wind_speed_kmh`
- `pressure_hpa`

Forecast-weather fields:

- `forecast_temperature_c`: Float, nullable.
- `forecast_humidity_percent`: Float, nullable.
- `forecast_rainfall_mm_hr`: Float, nullable.
- `forecast_cloud_cover_percent`: Float, nullable.
- `forecast_wind_speed_kmh`: Float, nullable.
- `forecast_precipitation_probability_percent`: Float, nullable.
- `forecast_weather_source`: String(255), nullable.
- `forecast_weather_issued_at`: DateTime(timezone), nullable.

Audit fields:

- `source_quality_status`: String(32), not null, indexed.
- `created_at`: DateTime(timezone), not null.

The unique index `(feature_timestamp, horizon_hours)` prevents duplicate
direct-horizon rows.

### 12.2 `demand_forecast_results`

Core fields:

- `id`: Integer primary key.
- `forecast_timestamp`, `generated_at`: DateTime(timezone), not null.
- `horizon_hours`: Integer, not null.
- `forecast_demand_mw`, `forecast_uncertainty_mw`: Float, not null.
- `model_name`: String(100), not null.
- `model_version`: String(64), not null.
- `baseline_name`: String(100), not null.
- `baseline_forecast_mw`: Float, not null.

Validation Float fields:

- `mae`
- `rmse`
- `mape`
- `residual_std`
- Confidence lower and upper.
- Confidence level.
- P10, P50, and P90.

Audit fields:

- `ml_beats_baseline`: Boolean, not null.
- `quality_status`: String(32), not null.
- `feature_profile`: String(64), not null.
- `validation_status`: String(32), not null.
- Training span, train-row count, and test-row count: Integer, not null.
- `candidate_metrics`, `feature_importance`, `similar_examples`,
  `contributing_factors`: Text, not null, serialized JSON.
- `training_start_at`, `training_end_at`: DateTime(timezone), nullable.
- `fallback_reason`: Text, nullable.
- Temperature correlation and similar-period forecast: Float, nullable.
- `created_at`: DateTime(timezone), not null.

Indexes:

- `forecast_timestamp`
- `(forecast_timestamp, horizon_hours)`
- `quality_status`

### 12.3 `scada_replay_forecast_results`

Identity and timing fields:

- `id`: Integer primary key.
- `source_cursor_at`, `feature_timestamp`, `forecast_timestamp`,
  `generated_at`: DateTime(timezone), not null.
- `horizon_hours`: Integer, not null.

Forecast and baseline fields:

- `forecast_demand_mw`, `forecast_uncertainty_mw`,
  `baseline_forecast_mw`: Float, not null.
- `model_name`, `baseline_name`: String(100), not null.
- `model_version`: String(64), not null.
- `quality_status`: String(32), not null.

Validation fields:

- `mae`, `rmse`, `mape`, `residual_std`, `baseline_mae`: Float, not null.
- `ml_beats_baseline`: Boolean, not null.
- `feature_profile`: String(64), not null.
- `validation_status`: String(32), not null.
- `training_span_hours`, `train_row_count`, `test_row_count`,
  `training_rows`: Integer, not null.
- `candidate_metrics`: Text, not null.

Interval and evidence fields:

- `confidence_lower_mw`, `confidence_upper_mw`, `confidence_level`,
  `p10_demand_mw`, `p50_demand_mw`, `p90_demand_mw`: Float, not null.
- `training_start_at`, `training_end_at`: DateTime(timezone), nullable.
- `feature_importance`: Text, not null.
- `fallback_reason`: Text, nullable.
- `temperature_load_correlation`, `similar_period_forecast_mw`: Float,
  nullable.
- `similar_examples`, `contributing_factors`: Text, not null.

The unique index `(source_cursor_at, horizon_hours)` keeps one result for one
cursor and horizon.

## 13. Users

`users` contains:

| Field | Type | Null | Constraint |
| --- | --- | --- | --- |
| `id` | Integer | No | Primary key |
| `username` | String(50) | No | Unique and indexed |
| `email` | String(255) | No | Unique and indexed |
| `full_name` | String(150) | Yes | None |
| `password_hash` | String(255) | No | None |
| `role` | String(50) | No | Default `operator` |
| `is_active` | Boolean | No | Default true |
| `created_at`, `updated_at` | DateTime(timezone) | No | Database time |

No authentication or user-management service uses this table.

Treat it as partially implemented.

## 14. Derived Grid Formulas

```text
reserve_margin_mw = available_capacity_mw - current_demand_mw
```

```text
reserve_margin_percent =
    reserve_margin_mw / current_demand_mw * 100
```

```text
online_spare_mw = online_capacity_mw - current_demand_mw
```

These are WGDSS analytical values.

They are not confirmed official T&TEC operating definitions.

Corrected System Spin remains a separate imported value.

## 15. Time-Zone Treatment

- SCADA source time uses `America/Port_of_Spain`.
- Source models use timezone-aware `DateTime` declarations.
- SQLite can return naive values even when the SQLAlchemy field declares a
  timezone.
- Some frozen-model feature rows use naive local civil time because the
  artifact schema requires it.
- Code must convert explicitly before it compares aware and naive values.
- Do not join records by row number.
- Use observation time, availability time, and forecast issue time.

## 16. Data-Quality Controls

Implemented:

- Source SHA-256.
- Import source uniqueness.
- Raw record hash.
- Raw and normalized quality.
- Interval duration.
- Duplicate reporting.
- Coverage limits.
- Anomaly flags.
- Missing-field records.
- Field provenance.
- Availability time.
- Exact replay cursor.
- Forecast training-period metadata.

Not implemented as database constraints:

- Universal engineering-unit checks.
- MW range checks.
- Humidity and cloud check constraints.
- Foreign keys for `snapshot_id`.
- General audit events.
- Row-level ownership.
- Retention enforcement.

## 17. Retention, Backup, Restore, and Archival

No automated retention, backup, restore, or archival process exists.

Required confirmations:

- Recovery Point Objective.
- Recovery Time Objective.
- Backup schedule.
- Encryption.
- Retention period for raw SCADA.
- Retention period for model features and results.
- Off-site storage.
- Restore test frequency.
- PostgreSQL high availability.
- Legal and operational data ownership.

For a local SQLite backup:

1. Stop the backend.
2. Copy `backend/wgdss.db`.
3. Record the Git commit and migration head.
4. Copy the active model artifact separately.
5. Store the files in an approved location.

This is not a production backup design.

## 18. Sensitive Data

Treat these records as restricted:

- SCADA source names and paths.
- Tag maps.
- Source timestamps.
- Grid telemetry.
- Model inputs and outputs.
- User credentials.
- Import validation reports.
- Experiment source copies.

The repository has no row encryption or field encryption.

Database transport security and at-rest encryption require deployment design.

## 19. Ownership

Current code ownership is not assigned in the repository.

Proposed ownership areas require confirmation:

| Area | Proposed owner |
| --- | --- |
| Schema and migrations | WGDSS backend maintainer and database administrator |
| SCADA raw records | T&TEC OT/OSI data owner |
| Weather records | WGDSS application owner |
| Forecast data | Forecast/model owner |
| Risk and recommendation records | Control engineering policy owner |
| User records | Identity and security owner |
| Backup and restore | Database operations owner |
