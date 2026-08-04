# Data Dictionary

## 1. Purpose

This document defines the canonical WGDSS data terms.

Use code field names in APIs and database work.

Do not rename a source SCADA tag in the raw record.

## 2. Status Rules

| Status | Meaning |
| --- | --- |
| Implemented | The current code reads, stores, calculates, or returns the field |
| Prototype | The code uses the field, but policy or semantic approval is incomplete |
| Requires confirmation | T&TEC or OSI engineering must confirm the meaning, unit, range, or use |
| Proposed | The field is not in the current active contract |

Source engineering-unit metadata is absent from the reviewed trend exports.

MW and degrees Celsius are current prototype interpretations.

## 3. Source SCADA Columns

| Source column | Canonical raw field | Use |
| --- | --- | --- |
| `Pen Index` | `pen_index` | Source point or row index |
| `Name` | `tag_name` | Source tag |
| `Start Time` | `start_time` | Interval start |
| `End Time` | `end_time` | Interval end |
| `Min Time` | `min_time` | Time of interval minimum |
| `Min Value` | `min_value` | Interval minimum |
| `Max Time` | `max_time` | Time of interval maximum |
| `Max Value` | `max_value` | Interval maximum |
| `Avg Value` | `avg_value` | Interval value used by WGDSS |
| `Quality` | `quality` | Raw source quality |

The importer preserves raw and normalized values.

## 4. Known SCADA Mapping

| Source tag | Canonical variable | Snapshot/API field | Current interpretation | Confirmation |
| --- | --- | --- | --- | --- |
| `PTL132 GENERATION TOTALS` | `system_generation_total_mw` | `current_demand_mw` | System demand or load proxy | Required |
| `MHO132 AVERAGE AMBIENT TEMPERATURE` | `ambient_temperature_c` | `temperature_c` | Ambient temperature | Required |
| `MHO132 TRINIDAD AVERAGE AMBIENT TEMP` | `ambient_temperature_c` | `temperature_c` | Ambient temperature alias | Required |
| `GSYS SYSTEM_CORRECTED_SPIN_TOTAL` | `corrected_spinning_reserve_mw` | `spinning_reserve_mw` | Corrected System Spin | Required |
| `GSYS SYSTEM_AVAIL_TOTAL` | `total_available_capacity_mw` | `available_capacity_mw` or TA | Total Available | Required |
| `GSYS SYSTEM_ONLN_TOTAL` | `total_running_available_capacity_mw` | `online_capacity_mw` or TRA | Total Running Availability | Required |

Corrected System Spin is a separate source field.

Do not reconstruct it from TRA minus demand.

## 5. Core Field Summary

| Canonical name | Definition | Unit | Primary source | Database location | Status |
| --- | --- | --- | --- | --- | --- |
| `timestamp` | Observation, issue, target, or valid time for one record | ISO-8601 date-time | Source or WGDSS clock | Most time-series tables | Implemented |
| `current_demand_mw` | Demand or load at the issue time | MW, requires confirmation | `PTL132 GENERATION TOTALS` or provider | `grid_data`, `scada_grid_snapshots`, training rows | Prototype |
| `temperature_c` | Ambient air temperature | degrees Celsius | SCADA or weather provider | Weather, forecast, SCADA, and training tables | Implemented; SCADA unit requires confirmation |
| `humidity_percent` | Relative humidity | Percent | Weather provider | Weather and forecast tables, training rows | Implemented |
| `rainfall_mm_hr` | Rainfall intensity | Millimetres per hour | Weather provider | Weather and forecast tables, training rows | Implemented |
| `cloud_cover_percent` | Fraction of sky covered by cloud | Percent | Weather provider | Weather and forecast tables, training rows | Implemented |
| `wind_speed_kmh` | Wind speed | Kilometres per hour | Weather provider | Training rows and API; DB weather spelling is `wind_speed_kph` | Implemented |
| `available_capacity_mw` | Total Available (TA) interpretation | MW, requires confirmation | `GSYS SYSTEM_AVAIL_TOTAL` | SCADA snapshots and training rows | Prototype |
| `online_capacity_mw` | Total Running Availability (TRA) interpretation | MW, requires confirmation | `GSYS SYSTEM_ONLN_TOTAL` | SCADA snapshots and training rows | Prototype |
| `spinning_reserve_mw` | Imported Corrected System Spin | MW, requires confirmation | `GSYS SYSTEM_CORRECTED_SPIN_TOTAL` | Grid, SCADA snapshot, and training tables | Prototype |
| `forecast_demand_mw` | Model or accepted baseline demand estimate | MW | Forecast model service | Forecast-result tables and API | Implemented |
| `horizon_hours` | Time from issue to target | Hours | Dataset/model service | Training and forecast-result tables | Implemented |
| `forecast_uncertainty_mw` | Residual-based forecast spread | MW | Model validation | Forecast-result tables and API | Implemented |
| `probability_score` | Modeled probability that generation capacity is needed | 0 through 1 | Risk engine | Probability table and API | Implemented with prototype policy |
| `recommendation` | Advisory action text | Text | Recommendation engine | Recommendation and probability tables | Implemented, advisory only |
| `quality_status` | Normalized evidence quality | Code | Importer, provider, or aggregator | Source-specific tables | Implemented |
| `source` | Source system, file, provider, or method | Text | Ingestion or provider layer | Source-specific fields | Implemented |
| `is_stale` | True when evidence exceeds its configured age | Boolean | Data-quality service | API response; not a dedicated DB field | Implemented |
| `model_version` | Forecast artifact or model release identifier | Text | Model artifact or service | Forecast-result tables and API | Implemented |

## 6. Field Handling

### 6.1 `timestamp`

| Attribute | Rule |
| --- | --- |
| Canonical definition | Time attached to one observation, issue, availability event, forecast target, or record creation |
| Format | ISO-8601 at API boundaries; SQLAlchemy `DateTime(timezone=True)` in most tables |
| Expected range | Valid parseable source or application time; optional reporting-window limits can flag out-of-period rows |
| Precision | Source precision is preserved where available; aligned grid snapshots use civil hours |
| Null handling | Critical observation and target timestamps are not null; optional evidence times can be null |
| Invalid handling | Malformed timestamps reject a row or import path; future experiment records are counted and excluded |
| Frequency | Raw SCADA can be irregular; normalized grid and forecast data are hourly |
| Time zone | SCADA source uses `America/Port_of_Spain`; APIs should return explicit offsets |
| Model use | Controls chronological lags, availability, split, issue time, and target time |
| Risk use | Aligns one forecast and capacity state to one horizon |
| Database | All time-series and audit tables |
| Confirmation | OSI export timestamp semantics and finalization time require confirmation |

Do not join source rows by row number.

The SCADA alignment check rebuilds hourly demand from raw intervals. It uses
duration-weighted interval overlap and compares it with containing-interval
and nearest-interval midpoint methods on a chronological holdout. It then
compares stored hourly demand with the rebuilt overlap result. A difference
greater than 0.1 MW is a reconciliation mismatch.

### 6.2 `current_demand_mw`

| Attribute | Rule |
| --- | --- |
| Definition | System demand or load proxy at the observation time |
| Source | `PTL132 GENERATION TOTALS`, replay provider, batch provider, or mock provider |
| Unit | MW, requires T&TEC confirmation |
| Expected range | Non-negative in grid normalization; static experiment provisional range is 0 through 2500 |
| Precision | Database Float; aligned SCADA snapshot rounds to 4 decimal places |
| Null handling | Raw aligned snapshot can be null and records the missing field; grid API requires a value |
| Invalid handling | Non-numeric and non-finite values fail import; negative grid values fail normalization |
| Frequency | Raw interval source; normalized hourly |
| Time zone | Source interval in `America/Port_of_Spain` |
| Model use | Target, current state, lags, rolling values, rates, and baseline |
| Risk use | Forecast demand derives from it; current value anchors load rise |
| Database | `grid_data.current_demand_mw`, `scada_grid_snapshots.current_demand_mw`, `forecast_training_rows` |
| Confirmation | Source tag semantics and unit |

The 0 through 2500 bound is an experiment warning range. It is not an approved
operating limit.

### 6.3 `temperature_c`

| Attribute | Rule |
| --- | --- |
| Definition | Ambient air temperature |
| Source | SCADA temperature tag or weighted weather providers |
| Unit | degrees Celsius |
| Expected range | Static experiment provisional range is -10 through 60; provider schemas do not set a universal bound |
| Precision | Database Float; SCADA aligned value rounds to 4 decimals; UI can round for display |
| Null handling | SCADA snapshot and training features allow null; weather API current value is required |
| Invalid handling | Non-finite source values fail; out-of-range experiment values receive a warning |
| Frequency | Raw SCADA interval or hourly weather |
| Time zone | Source time or forecast valid time |
| Model use | Observed, lagged, rolling, rate, and forecast feature |
| Risk use | Indirect through demand forecast and weather drivers |
| Database | Weather, forecast, SCADA snapshot, calibration, replay, and training tables |
| Confirmation | SCADA unit, sensor aggregation, and point semantics |

### 6.4 `humidity_percent`

| Attribute | Rule |
| --- | --- |
| Definition | Relative humidity |
| Source | Weighted weather-provider points |
| Unit | Percent |
| Expected range | 0 through 100 is the provider domain; no database check constraint exists |
| Precision | Database Float for observations and training; forecast table stores Integer |
| Null handling | Current weather API requires it; training and point samples allow null |
| Invalid handling | Provider normalization must reject or normalize unusable values; database does not enforce range |
| Frequency | Hourly |
| Time zone | Observation or forecast valid time |
| Model use | Observed and forecast feature |
| Risk use | Indirect through demand forecast and explanatory drivers |
| Database | `weather_observations`, `forecasts`, `forecast_training_rows` |
| Confirmation | Regional weight policy requires approval |

### 6.5 `rainfall_mm_hr`

| Attribute | Rule |
| --- | --- |
| Definition | Rainfall intensity during the period |
| Source | Weighted weather-provider points |
| Unit | Millimetres per hour |
| Expected range | Non-negative expected; no database check constraint exists |
| Precision | Float |
| Null handling | Current weather API requires it; training feature can be null; persisted weather defaults to 0 |
| Invalid handling | Provider normalization handles source failure; do not replace unknown rain with zero without provenance |
| Frequency | Hourly |
| Time zone | Observation or forecast valid time |
| Model use | Observed and forecast feature |
| Risk use | Indirect through demand forecast and drivers |
| Database | Weather, forecast, replay, and training tables |
| Confirmation | Provider precipitation-to-rate interpretation |

### 6.6 `cloud_cover_percent`

| Attribute | Rule |
| --- | --- |
| Definition | Fraction of the sky covered by cloud |
| Source | Weighted weather-provider points |
| Unit | Percent |
| Expected range | 0 through 100 expected; no database check constraint exists |
| Precision | Float |
| Null handling | Current weather API requires it; training feature can be null; persisted weather defaults to 0 |
| Invalid handling | Failed provider field reduces source coverage and can degrade the aggregation |
| Frequency | Hourly |
| Time zone | Observation or forecast valid time |
| Model use | Observed and forecast feature |
| Risk use | Indirect through demand forecast and weather drivers |
| Database | Weather, forecast, replay, and training tables |
| Confirmation | Regional weight policy |

### 6.7 `wind_speed_kmh`

| Attribute | Rule |
| --- | --- |
| Definition | Wind speed |
| Source | Weighted weather providers |
| Unit | Kilometres per hour |
| Expected range | Non-negative expected; no database check constraint exists |
| Precision | Float |
| Null handling | Current weather API requires it; training and weighted point values can be null |
| Invalid handling | Failed field reduces aggregation coverage |
| Frequency | Hourly |
| Time zone | Observation or forecast valid time |
| Model use | Observed and forecast feature |
| Risk use | Indirect through demand forecast and weather drivers |
| Database | `weather_observations.wind_speed_kph`, `forecasts.wind_speed_kph`, `forecast_training_rows.wind_speed_kmh` |
| Confirmation | API and database spelling should be standardized in a future migration |

### 6.8 `available_capacity_mw` (TA)

| Attribute | Rule |
| --- | --- |
| Definition | Current interpretation of Total Available |
| Source | `GSYS SYSTEM_AVAIL_TOTAL` |
| Unit | MW, requires confirmation |
| Expected range | Static experiment provisional range is 0 through 4000; grid normalization requires non-negative |
| Precision | Float; aligned snapshot rounds to 4 decimals |
| Null handling | Aligned SCADA and training rows allow null; grid API requires total available capacity |
| Invalid handling | Non-finite values fail; TRA greater than TA receives an anomaly flag |
| Frequency | Raw interval source; normalized hourly |
| Time zone | `America/Port_of_Spain` |
| Model use | Issue-time grid context only |
| Risk use | Context and fallback evidence; current capacity-risk basis is TRA |
| Database | `scada_grid_snapshots.available_capacity_mw`, `grid_data.total_available_capacity_mw`, training rows |
| Confirmation | Tag semantics, unit, and risk use |

### 6.9 `online_capacity_mw` (TRA)

| Attribute | Rule |
| --- | --- |
| Definition | Current interpretation of Total Running Availability |
| Source | `GSYS SYSTEM_ONLN_TOTAL` |
| Unit | MW, requires confirmation |
| Expected range | Static experiment provisional range is 0 through 3000; grid normalization requires non-negative generation |
| Precision | Float; aligned snapshot rounds to 4 decimals |
| Null handling | Aligned SCADA can be null; capacity risk becomes unavailable without accepted current TRA |
| Invalid handling | Non-finite values fail; demand above TRA and TRA above TA receive anomaly flags |
| Frequency | Raw interval source; normalized hourly |
| Time zone | `America/Port_of_Spain` |
| Model use | Issue-time grid context only; future observed TRA is not a demand target feature |
| Risk use | Current TRA is held for no-action risk; hypothetical starts create a separate planned path |
| Database | `scada_grid_snapshots.online_capacity_mw`, training rows; API uses `current_generation_mw` |
| Confirmation | Tag semantics and unit |

Do not call statistical future TRA a forecast. Operators control generation
availability.

### 6.10 `spinning_reserve_mw` and Corrected System Spin

| Attribute | Rule |
| --- | --- |
| Definition | Imported Corrected System Spin |
| Source | `GSYS SYSTEM_CORRECTED_SPIN_TOTAL` |
| Unit | MW, requires confirmation |
| Expected range | Static experiment provisional warning range is -500 through 1000; hourly snapshot flags a negative value |
| Precision | Float; aligned snapshot rounds to 4 decimals |
| Null handling | Grid response permits null and labels it `UNAVAILABLE_NOT_DERIVED` |
| Invalid handling | Non-finite source values fail; negative values are preserved with anomaly evidence |
| Frequency | Raw interval source; normalized hourly |
| Time zone | `America/Port_of_Spain` |
| Model use | Issue-time grid context, lag, and rate |
| Risk use | Context only under current capacity formula |
| Database | Grid, demo, SCADA snapshot, and training tables |
| Confirmation | Exact OSI/OpenCalc formula, sign meaning, unit, and quality use |

### 6.11 `forecast_demand_mw`

| Attribute | Rule |
| --- | --- |
| Definition | Demand estimate for a target time after the issue time |
| Source | Accepted ML candidate or baseline |
| Unit | MW |
| Expected range | Finite demand value; no database check constraint sets a universal range |
| Precision | Float; UI rounds for display |
| Null handling | Forecast-result tables require it; an unavailable model produces explicit fallback or unavailable status |
| Invalid handling | Candidate validation and baseline gate select a safe result; do not substitute a future observed value |
| Frequency | Direct horizons and full-day hourly graph |
| Time zone | Target timestamp |
| Model use | Primary output |
| Risk use | Demand distribution mean |
| Database | `demand_forecast_results`, `scada_replay_forecast_results` |
| Confirmation | Operational acceptance threshold |

### 6.12 `horizon_hours`

| Attribute | Rule |
| --- | --- |
| Definition | Whole hours between issue and target |
| Source | Forecast dataset and service |
| Unit | Hours |
| Expected range | Current live experiment supports direct horizons from its artifact; database uses Integer without a universal check |
| Precision | Whole integer |
| Null handling | Not null in training and forecast-result tables |
| Invalid handling | Unsupported artifact horizon is rejected or reported missing |
| Frequency | One row per issue and horizon |
| Time zone | Not applicable; issue and target times carry zones |
| Model use | Selects one direct-horizon model |
| Risk use | Maps demand uncertainty to a capacity time |
| Database | Training and forecast-result tables |
| Confirmation | Required operational horizon set |

### 6.13 `forecast_uncertainty_mw`

| Attribute | Rule |
| --- | --- |
| Definition | Residual-based spread used around the point forecast |
| Source | Chronological model validation |
| Unit | MW |
| Expected range | Positive for capacity-plan horizon schema; result table is Float without a check |
| Precision | Float |
| Null handling | Forecast-result and capacity-risk paths require it |
| Invalid handling | Missing valid uncertainty makes probability unavailable or degraded |
| Frequency | Per forecast horizon |
| Time zone | Same valid time as forecast |
| Model use | Validation and interval output |
| Risk use | Normal residual exceedance calculation |
| Database | Forecast-result tables |
| Confirmation | Distribution assumption and accepted calibration method |

### 6.14 `probability_score`

| Attribute | Rule |
| --- | --- |
| Definition | Probability that demand and reserve requirements exceed the modeled safe capacity |
| Source | Risk probability engine |
| Unit | Probability from 0 through 1 |
| Expected range | Pydantic enforces 0 through 1 |
| Precision | Float; UI can also show percent |
| Null handling | Compatibility API requires a number; missing evidence must use an unavailable status and warning path |
| Invalid handling | Out-of-range API response validation fails |
| Frequency | Per dashboard snapshot; detailed profile per horizon |
| Time zone | Issue time and risk horizon time |
| Model use | No |
| Risk use | Main output |
| Database | `probability_results.probability_score`, API response |
| Confirmation | Reserve target, status bands, and probability distribution |

The user interface labels this value `Generation Need`.

### 6.15 `recommendation`

| Attribute | Rule |
| --- | --- |
| Definition | Advisory text based on modeled risk and configured policy |
| Source | Recommendation and capacity-planning services |
| Unit | Text |
| Expected range | No database enum; current UI supports no-action, monitor, prepare, and add-generation concepts |
| Precision | Not applicable |
| Null handling | Recommendation API requires text |
| Invalid handling | Missing data must produce an unavailable or verification message, not an operating command |
| Frequency | Per dashboard snapshot |
| Time zone | Snapshot issue time |
| Model use | No |
| Risk use | Converts risk evidence to advisory text |
| Database | `recommendations`, `probability_results` |
| Confirmation | All action wording and thresholds |

WGDSS does not start or stop generation equipment.

### 6.16 `quality_status`

| Attribute | Rule |
| --- | --- |
| Definition | Normalized evidence quality |
| Source | Provider, importer, alignment service, or model service |
| Unit | Code |
| Expected range | Grid API uses `GOOD`, `UNCERTAIN`, `BAD`, `STALE`; SCADA raw normalization also uses lowercase source-quality categories |
| Precision | Not applicable |
| Null handling | Critical normalized tables require a status |
| Invalid handling | Unknown source quality is preserved as unknown or excluded by policy |
| Frequency | Per record or snapshot |
| Time zone | Same as record |
| Model use | Controls feature-row acceptance and status |
| Risk use | Can make capacity risk unavailable or add a warning |
| Database | Most provider, SCADA, and forecast tables |
| Confirmation | OSI quality code map |

Raw quality mapping:

| Raw value | Default normalized value |
| --- | --- |
| `Good` | `good` |
| `Questionable` | `uncertain` |
| `Other` | `unknown` |
| Blank or unrecognized | `unknown` |

Do not assume `Other` means bad.

### 6.17 `source`

| Attribute | Rule |
| --- | --- |
| Definition | Provider, file, system, archive, model, or method that produced a value |
| Unit | Text |
| Expected range | Non-empty for required provenance paths |
| Precision | Exact identifier where possible |
| Null handling | Some compatibility fields allow null; critical SCADA and model evidence should not |
| Invalid handling | Missing source reduces quality or makes evidence unavailable |
| Frequency | Per record or response |
| Time zone | Not applicable |
| Model use | Records forecast weather and training provenance |
| Risk use | Explains capacity and forecast evidence |
| Database | Provider fields, SCADA source fields, forecast model fields |
| Confirmation | Approved provider and tag identifiers |

### 6.18 `is_stale`

| Attribute | Rule |
| --- | --- |
| Definition | True when evidence age exceeds its configured threshold |
| Unit | Boolean |
| Source | Dashboard data-quality service |
| Expected range | `true` or `false` |
| Precision | Not applicable |
| Null handling | API defaults to `false`; age can be null when observation time is absent |
| Invalid handling | Missing observation time must not be treated as fresh evidence |
| Frequency | Per dashboard snapshot |
| Time zone | Age uses observation and evaluation times |
| Model use | Model status can reject stale forecast evidence |
| Risk use | Stale current TRA can make capacity risk unavailable |
| Database | API `DataQualityResponse`; source ages remain in source tables |
| Confirmation | Stale thresholds |

### 6.19 `model_version`

| Attribute | Rule |
| --- | --- |
| Definition | Identifier for the selected forecast implementation or artifact |
| Unit | Text |
| Source | Model artifact metadata or model service |
| Expected range | Non-empty in persisted forecast results |
| Precision | Exact release identifier |
| Null handling | Frozen metadata can be null when artifact load fails; persisted result requires a value |
| Invalid handling | Artifact hash mismatch fails closed |
| Frequency | Per artifact and forecast result |
| Time zone | Training and creation times are separate fields |
| Model use | Identifies model behavior |
| Risk use | Provides provenance for demand distribution |
| Database | Forecast-result tables; API model status |
| Confirmation | Release and approval process |

## 7. Derived Grid Fields

| Field | Formula | Status |
| --- | --- | --- |
| `reserve_margin_mw` | `available_capacity_mw - current_demand_mw` | WGDSS analytical field |
| `reserve_margin_percent` | `reserve_margin_mw / current_demand_mw * 100` | WGDSS analytical field |
| `online_spare_mw` | `online_capacity_mw - current_demand_mw` | WGDSS analytical field |

These formulas are not confirmed official utility definitions.

## 8. Weighted Regional Weather Points

The same prototype points and weights apply to supported weather fields.

| Point | Weight | Type |
| --- | ---: | --- |
| Piarco / East-West Corridor | 1.10 | Mixed residential and commercial |
| Port of Spain | 1.60 | Dense commercial and residential |
| Chaguanas | 1.50 | Dense residential and commercial |
| San Fernando | 1.40 | Dense residential and commercial |
| Arima | 1.25 | Residential and commercial |
| Diego Martin | 1.20 | Dense residential |
| Penal / Debe | 0.90 | Residential and mixed |
| Sangre Grande | 0.80 | Regional residential |
| Mayaro | 0.30 | Lower-density residential |
| Scarborough | 0.50 | Tobago commercial and residential |
| Point Lisas | 0.50 | Industrial reference |

These are not official T&TEC load-zone weights.

## 9. Forecast Metrics

| Field | Definition | Status |
| --- | --- | --- |
| `mae` | Mean Absolute Error | Implemented |
| `rmse` | Root Mean Squared Error | Implemented |
| `mape` | Mean Absolute Percentage Error; zero actual values are excluded | Implemented |
| `wape` | Weighted Absolute Percentage Error with a zero-denominator safeguard | Proposed |
| `residual_std` | Standard deviation of chronological validation residuals | Implemented |
| `peak_error_mw` | Absolute difference between observed and predicted peak values | Implemented |
| `prediction_interval_coverage` | Fraction of actual values inside the prediction interval | Implemented during evaluation |
| `error_by_horizon` | Error grouped by +1h through +6h | Implemented |
| `error_by_hour` | Error grouped by target hour | Proposed |
| `error_by_temperature_band` | Error grouped by temperature range | Proposed |
| `p10_demand_mw` | Lower forecast quantile | Implemented |
| `p50_demand_mw` | Median or point forecast | Implemented |
| `p90_demand_mw` | Upper forecast quantile | Implemented |
| `ml_beats_baseline` | True when the accepted candidate beats its baseline under the model service rule | Implemented |
| `validation_status` | Model validation outcome | Implemented |
| `feature_importance` | Model explanation evidence | Implemented |

## 10. Risk and Plan Terms

| Field | Definition |
| --- | --- |
| `required_reserve_mw` | Configured prototype reserve target |
| `forecast_tra_mw` | TRA scenario used in one risk calculation |
| `projected_reserve_mw` | TRA scenario minus forecast demand |
| `reserve_surplus_mw` | Amount above the reserve target |
| `reserve_deficit_mw` | Amount below the reserve target |
| `peak_risk_horizon_minutes` | Horizon with the highest modeled generation need |
| `peak_risk_timestamp` | Time with the highest modeled generation need |
| `drivers` | Factors that raise, reduce, warn, or provide context |
| `probability_method` | Probability calculation identifier |
| `formula_version` | Formula contract identifier |
| `recommended_actions` | Hypothetical aggregate start blocks |
| `start_by` | Advisory manual-action deadline |
| `expected_online_at` | Expected time when a hypothetical block contributes |
| `baseline_profile` | Current TRA held with no action |
| `post_plan_profile` | Hypothetical TRA after proposed starts |
| `capacity_risk_percent` | Continuous generation-need probability expressed as percent |
| `capacity_status` | Discrete policy label applied to the continuous probability |
| `conservative_shortfall_mw` | Forecast upper bound minus safe online capacity, limited to zero or more |
| `demand_ramp_mw_per_hour` | Forecast demand change divided by horizon hours |
| `first_unprotected_at` | First forecast time that remains above the target risk after a plan |
| `system_suggestion` | Machine-generated advisory text for operator review |
| `system_suggestion_basis` | Evidence used to create the advisory text |
| `reason_code` | Proposed stable identifier for one risk or suggestion reason. The current API uses driver categories. |

No field in this section is an automatic control command.

## 11. SCADA and OSI Integration Fields

This section defines the common integration envelope.

The current file importer implements a subset of this envelope.

| Canonical field | Definition | Current location | Status |
| --- | --- | --- | --- |
| `source_system` | System that supplied the source record | `scada_raw_measurements.source_system` | Implemented |
| `source_provider` | File or transport method that supplied the record | `scada_raw_measurements.source_provider` | Implemented |
| `source_record_id` | Stable source event or revision identifier | Not stored | Proposed |
| `source_tag_raw` | Source tag text before canonical mapping | `scada_raw_measurements.source_tag_raw` | Implemented |
| `canonical_variable` | Approved WGDSS name for a source field | `scada_raw_measurements.canonical_variable` | Implemented; mapping requires confirmation |
| `start_time` | Start of a source interval | `scada_raw_measurements.start_time` | Implemented |
| `end_time` | End of a source interval | `scada_raw_measurements.end_time` | Implemented |
| `observed_at` | Time of an instantaneous source observation | Not stored as a raw live field | Proposed |
| `available_at` | Earliest time WGDSS could use complete evidence | `scada_grid_snapshots.available_at` | Implemented for aligned snapshots |
| `received_at` | Time the integration service received a source record | Not stored as a raw live field | Proposed |
| `created_at` | Time WGDSS stored the record | SCADA raw and snapshot tables | Implemented |
| `quality` | Unmodified source quality text or status | `scada_raw_measurements.quality` | Implemented |
| `normalized_quality` | WGDSS quality category after an approved mapping | `scada_raw_measurements.normalized_quality` | Implemented with provisional map |
| `engineering_unit` | Unit supplied by the source metadata | `scada_raw_measurements.engineering_unit` | Field implemented; source value requires confirmation |
| `interval_seconds` | Source interval duration | `scada_raw_measurements.interval_seconds` | Implemented |
| `aggregation` | Source value method, such as interval summary | `scada_raw_measurements.aggregation` | Implemented |
| `value_mode` | Recorded, interpolated, or summary retrieval mode | Not stored separately | Proposed |
| `record_hash` | Stable hash for exact record identity | `scada_raw_measurements.record_hash` | Implemented |
| `revision_id` | Source revision identity | Not stored | Proposed |
| `is_backfill` | True when a delayed range is delivered after the live watermark | Not stored | Proposed |
| `anomaly_flags` | Machine-readable validation findings | Raw and snapshot SCADA tables | Implemented |
| `source_metadata` | Mapping, source, and audit evidence | `scada_raw_measurements.source_metadata` | Implemented |
| `watermark` | Latest complete source or processing time | Provider and batch state | Partially implemented |
| `mapping_version` | Approved tag, unit, and quality mapping release | Not a dedicated column | Proposed |

### 11.1 OSI value modes

| Mode | Definition | Handling | Status |
| --- | --- | --- | --- |
| Recorded | A value stored as a source event | Preserve source time, value, quality, and unit | Proposed live mode |
| Interpolated | A value calculated between recorded events | Label it and preserve interpolation evidence | Proposed live mode |
| Summary | A value calculated over an interval | Preserve summary type and interval boundaries | Implemented for current file export as `interval_summary` |
| Digital state | A categorical source state | Preserve the source state and use an approved mapping | Proposed; no approved unit-status mapping |

Do not present an interpolated or summary value as an instantaneous observed
value.

### 11.2 Source and availability time

`timestamp` and `available_at` have different purposes.

`timestamp` identifies the source observation or aligned interval.

`available_at` identifies when the complete evidence became usable.

A forecast issued at time `t` must use only evidence with
`available_at <= t`.

Late records and backfills must not change an already issued forecast.

### 11.3 Production confirmation rule

The following values must come from approved source metadata:

- Source tag.
- Semantic definition.
- Engineering unit.
- Data type.
- Sampling or summary frequency.
- Source timezone.
- Quality meaning.
- Owner.

Do not infer these values from a point name.

## 12. Model Release Fields

| Field | Definition | Current treatment | Status |
| --- | --- | --- | --- |
| `dataset_version` | Identifier for the exact normalized training dataset | Source hashes exist, but no single version exists | Proposed |
| `model_version` | Identifier for model behavior and feature contract | `demand-forecast-v5.0` | Implemented |
| `artifact_schema_version` | Frozen package format | `wgdss-frozen-demand-model-v2` | Implemented |
| `artifact_hash` | SHA-256 of the frozen package | Calculated and optionally pinned | Implemented; production pin should be required |
| `code_version` | Source-control commit used for training and export | Not stored in artifact | Proposed |
| `feature_profile` | Feature-contract identifier | `demand_weather_grid_state_v5` | Implemented |
| `feature_columns` | Ordered base input fields | Stored in artifact | Implemented |
| `feature_names` | Ordered final model-vector fields | Stored in artifact | Implemented |
| `fill_values` | Training-only values used for missing inputs | Stored in fitted transform | Implemented |
| `clipping_bounds` | Training-only lower and upper feature bounds | Stored in fitted transform | Implemented |
| `scaler` | Fitted numeric scaler when required by the estimator | Stored for Ridge candidates | Implemented when applicable |
| `encoder` | Fitted categorical encoder | No fitted encoder is used | Not applicable to current model |
| `hyperparameters` | Selected estimator configuration | Stored in selected candidate | Implemented |
| `training_start_at` | Earliest training time | Stored in artifact | Implemented |
| `training_end_at` | Latest training target time | Stored and leakage checked | Implemented |
| `training_source_hashes` | Source hashes used by the package | Stored in artifact | Implemented |
| `validation_metrics` | Chronological holdout evidence | Stored by horizon | Implemented |
| `baseline_comparison` | Selected baseline and improvement evidence | Stored by horizon | Implemented |
| `residual_uncertainty_mw` | Forecast residual spread for one horizon | Stored by horizon | Implemented |
| `dependency_versions` | Exact runtime package versions | Not stored in artifact | Proposed |
| `approval_status` | Named review and release decision | Not stored | Proposed |
| `known_limitations` | Release-specific limits | Documented outside artifact | Partially implemented |
