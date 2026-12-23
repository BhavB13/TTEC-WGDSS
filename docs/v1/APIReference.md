# API Reference

## 1. Purpose

This document describes the FastAPI routes in the current repository.

The source of truth is:

- `backend/app/main.py`
- `backend/app/api`
- `backend/app/schemas`

## 2. Common Contract

| Item | Value |
| --- | --- |
| API version | Application version `0.1.0` |
| Canonical prefix | `/api/v1` |
| OpenAPI page | `/docs` |
| OpenAPI JSON | `/openapi.json` |
| Data format | JSON, except multipart upload |
| Authentication | Not implemented |
| Authorization | Not implemented |
| API response cache header | `Cache-Control: no-store` |

The middleware also returns:

- `X-Request-ID`
- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- `Referrer-Policy: no-referrer`

Use `X-Request-ID` when you review backend logs.

FastAPI returns this structure for request validation errors:

```json
{
  "detail": [
    {
      "loc": ["query", "days"],
      "msg": "Input should be less than or equal to 14",
      "type": "less_than_equal"
    }
  ]
}
```

## 3. Route Classification

| Method | Canonical route | Classification | Response model |
| --- | --- | --- | --- |
| GET | `/` | Implemented root route | Unnamed JSON object |
| GET | `/api/v1/health` | Implemented | `HealthResponse` |
| GET | `/api/v1/dashboard/snapshot` | Implemented | `DashboardSnapshotResponse` |
| GET | `/api/v1/weather/current` | Implemented | `CurrentWeatherResponse` |
| GET | `/api/v1/weather/forecast` | Implemented | `list[ForecastResponse]` |
| GET | `/api/v1/grid/status` | Implemented; mock provider is the default | `GridStatusResponse` |
| GET | `/api/v1/recommendations` | Implemented | `RecommendationResponse` |
| GET | `/api/v1/storm/tracking` | Implemented optional source | `StormTrackingResponse` |
| GET | `/api/v1/replay/status` | Implemented demonstration/replay route | `ReplayStatusResponse` |
| POST | `/api/v1/replay/control` | Implemented state-changing replay route | `ReplayStatusResponse` |
| POST | `/api/v1/capacity-plan/evaluate` | Implemented advisory what-if route | `CapacityPlanResponse` |
| GET | `/api/v1/experiments/live-scada-snapshot/status` | Implemented experiment route | `LiveScadaExperimentStatus` |
| GET | `/api/v1/experiments/live-scada-snapshot/sessions/latest` | Implemented experiment route | `LiveScadaTestSession` |
| POST | `/api/v1/experiments/live-scada-snapshot/sessions/run` | Implemented experiment route | `LiveScadaTestSession` |
| POST | `/api/v1/experiments/live-scada-snapshot/sessions/upload` | Implemented experiment route | `LiveScadaTestSession` |

The route set has no endpoint marked as deprecated in OpenAPI.

These hidden legacy aliases reuse the same route implementation:

| Legacy route | Canonical route | Status |
| --- | --- | --- |
| `/api/dashboard/snapshot` | `/api/v1/dashboard/snapshot` | Legacy compatibility |
| `/api/storm/tracking` | `/api/v1/storm/tracking` | Legacy compatibility |

The aliases are not duplicate business logic. They are not in OpenAPI.

## 4. Root

### `GET /`

**Purpose:** Confirm application identity and process availability.

**Authentication:** None.

**Parameters:** None.

**Request body:** None.

**Response schema:**

| Field | Type |
| --- | --- |
| `application` | string |
| `version` | string |
| `status` | string |

**Status codes:**

- `200`: Process responded.
- `500`: Unhandled application failure.

**Example:**

```http
GET /
```

```json
{
  "application": "T&TEC Weather-Based Generation Decision Support System",
  "version": "0.1.0",
  "status": "running"
}
```

**Source:** `backend/app/main.py`

**Dependencies:** Backend process only.

**Caching:** No service cache.

## 5. Health

### `GET /api/v1/health`

**Purpose:** Report database, provider, quota, calibration, and grid-provider
status.

**Authentication:** None.

**Parameters:** None.

**Request body:** None.

**Response schema: `HealthResponse`**

| Field | Type |
| --- | --- |
| `status` | string |
| `timestamp` | date-time |
| `database` | `ComponentHealth` |
| `weather_primary` | `ComponentHealth` |
| `weather_consensus` | `ComponentHealth` |
| `weather_consensus_secondary` | `ComponentHealth` |
| `weather_fallback` | `ComponentHealth` |
| `open_meteo_usage` | `ComponentHealth` |
| `weatherapi_usage` | `ComponentHealth` |
| `api_cost_mode` | `ComponentHealth` |
| `calibration` | `ComponentHealth` |
| `grid_provider` | `ComponentHealth` |

`ComponentHealth` contains `status` and `detail`.

**Status codes:**

- `200`: Health report returned. Inspect the body for `healthy` or `degraded`.
- `500`: Unhandled health-route failure.

**Example response excerpt:**

```json
{
  "status": "healthy",
  "timestamp": "2026-07-27T12:00:00Z",
  "database": {
    "status": "healthy",
    "detail": "Database connection available"
  },
  "grid_provider": {
    "status": "configured",
    "detail": "Configured grid provider: mock"
  }
}
```

The timestamp above is illustrative.

**Source:** `backend/app/api/health.py`

**Dependencies:** SQLAlchemy session, provider-health memory, provider quota
counters, calibration tables.

**Caching:** The route does not cache its response.

## 6. Dashboard Snapshot

### `GET /api/v1/dashboard/snapshot`

**Purpose:** Return one coherent dashboard payload.

**Authentication:** None.

**Query parameters:**

| Name | Type | Required | Default | Validation |
| --- | --- | --- | --- | --- |
| `latitude` | float | No | `10.5953` | -90 through 90 |
| `longitude` | float | No | `-61.3372` | -180 through 180 |
| `days` | integer | No | `7` | 1 through 14 |
| `force_refresh` | Boolean | No | `false` | Boolean |
| `selected_date` | date | No | null | ISO date |

**Request body:** None.

**Response schema: `DashboardSnapshotResponse`**

| Field | Type | Required |
| --- | --- | --- |
| `snapshot_id` | string | No |
| `weather` | `CurrentWeatherResponse` | Yes |
| `grid` | `GridStatusResponse` | Yes |
| `forecast` | `ForecastBundleResponse` | Yes |
| `probability` | `ProbabilityResponse` | Yes |
| `recommendation` | `RecommendationResponse` | Yes |
| `calibration` | `CalibrationSnapshotResponse` or null | No |
| `data_quality` | `DataQualityResponse` | Yes |
| `demand_forecast` | `DemandForecastBundleResponse` or null | No |
| `model_status` | `ModelStatusResponse` or null | No |
| `scada_status` | `ScadaStatusResponse` or null | No |
| `replay` | `ReplayDashboardResponse` or null | No |
| `capacity_plan` | `CapacityPlanResponse` or null | No |
| `time_context` | `DashboardTimeContextResponse` or null | No |
| `inference_provenance` | `InferenceProvenanceResponse` or null | No |

**Status codes:**

- `200`: Snapshot returned.
- `422`: Query validation or unavailable replay date.
- `503`: No complete replay dates are available for a requested seek path.
- `500`: Weather, grid, database, model, or aggregation failure was not
  recoverable.

**Example request:**

```http
GET /api/v1/dashboard/snapshot?days=2&selected_date=2026-06-20
```

**Example response shape:**

```json
{
  "snapshot_id": "<snapshot-id>",
  "weather": {
    "temperature_c": 29.0,
    "humidity_percent": 80.0,
    "rainfall_mm_hr": 0.2,
    "cloud_cover_percent": 60.0,
    "wind_speed_kmh": 18.0,
    "weather_condition": "<condition>",
    "heat_index_c": 32.0,
    "rain_severity": "<severity>",
    "provider_name": "<provider>"
  },
  "grid": {
    "current_demand_mw": 1000.0,
    "current_generation_mw": 1100.0,
    "total_available_capacity_mw": 1200.0,
    "reserve_margin_percent": 20.0,
    "grid_status": "<status>",
    "demand_period": "<period>",
    "source_provider": "<provider>"
  },
  "forecast": {},
  "probability": {},
  "recommendation": {},
  "data_quality": {}
}
```

The values are illustrative. The complete generated schema is available at
`/openapi.json`.

**Source:** `backend/app/api/dashboard.py`,
`backend/app/schemas/dashboard.py`

**Dependencies:** Dashboard service, weather service, grid provider, replay
service, forecast service, risk engine, capacity planner, database.

**Caching:** Weather and storm dependencies have service caches. Replay
forecasts use an in-process cache. The dashboard response itself has
`Cache-Control: no-store`. `force_refresh=true` bypasses supported weather
caches.

## 7. Current Weather

### `GET /api/v1/weather/current`

**Purpose:** Return normalized current weather for one coordinate.

**Authentication:** None.

**Query parameters:**

| Name | Type | Required | Default | Validation |
| --- | --- | --- | --- | --- |
| `latitude` | float | No | `10.5953` | -90 through 90 |
| `longitude` | float | No | `-61.3372` | -180 through 180 |

**Request body:** None.

**Response schema: `CurrentWeatherResponse`**

Required fields are:

- `temperature_c`
- `humidity_percent`
- `rainfall_mm_hr`
- `cloud_cover_percent`
- `wind_speed_kmh`
- `weather_condition`
- `heat_index_c`
- `rain_severity`
- `provider_name`

Optional fields are `timestamp`, `wind_direction_deg`, `pressure_hpa`,
`temperature_aggregation`, and `weather_aggregation`.

**Status codes:**

- `200`: Weather returned.
- `422`: Coordinate validation failed.
- `500`: All weather providers failed.

**Example:**

```http
GET /api/v1/weather/current?latitude=10.5953&longitude=-61.3372
```

```json
{
  "timestamp": "2026-07-27T12:00:00-04:00",
  "temperature_c": 29.0,
  "humidity_percent": 80.0,
  "rainfall_mm_hr": 0.0,
  "cloud_cover_percent": 50.0,
  "wind_speed_kmh": 18.0,
  "weather_condition": "<condition>",
  "heat_index_c": 32.0,
  "rain_severity": "DRY",
  "provider_name": "<provider>"
}
```

The values are illustrative.

**Source:** `backend/app/api/weather.py`,
`backend/app/schemas/weather.py`

**Dependencies:** `WeatherService` and configured providers.

**Caching:** In-process cache. Default time-to-live is 300 seconds.

## 8. Weather Forecast

### `GET /api/v1/weather/forecast`

**Purpose:** Return normalized hourly weather forecast periods.

**Authentication:** None.

**Query parameters:**

| Name | Type | Required | Default | Validation |
| --- | --- | --- | --- | --- |
| `latitude` | float | No | `10.5953` | -90 through 90 |
| `longitude` | float | No | `-61.3372` | -180 through 180 |
| `days` | integer | No | `7` | 1 through 14 |

**Request body:** None.

**Response schema:** Array of `ForecastResponse`.

Each item requires:

- Forecast timestamp.
- Temperature.
- Humidity.
- Rainfall.
- Cloud cover.
- Wind speed.
- Condition.
- Heat index.
- Precipitation probability.
- Confidence.
- Rain severity.
- Provider name.

Each item can also include wind direction, pressure, source counts, source
names, source synchronization status, spread values, and regional aggregation.

**Status codes:**

- `200`: Forecast list returned.
- `422`: Query validation failed.
- `500`: All weather providers failed or returned no usable forecast.

**Example request:**

```http
GET /api/v1/weather/forecast?days=1
```

**Example response item:**

```json
[
  {
    "forecast_timestamp": "2026-07-27T13:00:00-04:00",
    "temperature_c": 30.0,
    "humidity_percent": 78.0,
    "rainfall_mm_hr": 0.2,
    "cloud_cover_percent": 65.0,
    "wind_speed_kmh": 19.0,
    "weather_condition": "<condition>",
    "heat_index_c": 34.0,
    "precipitation_probability_percent": 40.0,
    "confidence_score": 0.8,
    "rain_severity": "LIGHT",
    "provider_name": "<provider>",
    "source_count": 2,
    "source_names": ["<provider-1>", "<provider-2>"],
    "source_sync_status": "<status>"
  }
]
```

The values are illustrative.

**Source:** `backend/app/api/weather.py`,
`backend/app/schemas/forecast.py`

**Dependencies:** `WeatherService`, provider consensus, weighted aggregation.

**Caching:** In-process cache. Default time-to-live is 300 seconds.

## 9. Grid Status

### `GET /api/v1/grid/status`

**Purpose:** Return normalized status from the selected grid provider.

**Authentication:** None.

**Parameters:** None.

**Request body:** None.

**Response schema: `GridStatusResponse`**

Required fields:

- `current_demand_mw`
- `current_generation_mw`
- `total_available_capacity_mw`
- `reserve_margin_percent`
- `grid_status`
- `demand_period`
- `source_provider`

Optional or defaulted fields include timestamp, Corrected System Spin,
generation units, receive time, quality, and missing fields.

**Status codes:**

- `200`: Grid status returned.
- `500`: Provider failed or required telemetry was invalid.

**Example response:**

```json
{
  "timestamp": "2026-06-20T02:00:00-04:00",
  "current_demand_mw": 1028.0,
  "current_generation_mw": 1128.0,
  "total_available_capacity_mw": 1300.0,
  "reserve_margin_percent": 26.46,
  "spinning_reserve_mw": 100.0,
  "spinning_reserve_source": "<source>",
  "grid_status": "<status>",
  "demand_period": "<period>",
  "source_provider": "<provider>",
  "quality_status": "GOOD",
  "missing_fields": []
}
```

The values other than the documented June demand example are illustrative.

**Source:** `backend/app/api/generation.py`,
`backend/app/schemas/generation.py`

**Dependencies:** `GridService` and provider factory.

**Caching:** No route cache.

**Mock status:** `GRID_PROVIDER=mock` is the code default. The route is real,
but its default telemetry is demonstration data.

## 10. Recommendation

### `GET /api/v1/recommendations`

**Purpose:** Build a dashboard snapshot and return its recommendation section.

**Authentication:** None.

**Query parameters:** `latitude` and `longitude` use the same validation and
defaults as current weather.

**Request body:** None.

**Response schema: `RecommendationResponse`**

The schema contains:

- Probability and capacity-risk values.
- Risk and capacity status.
- 30-minute and 60-minute demand.
- Factors and reason.
- Advisory action and capacity fields.
- Risk profile and highest-risk time.
- Forecast bounds and reserve evidence.
- Drivers, quality warnings, method, basis, and formula version.
- Compatibility field `recommendation`.

The route does not send a control command.

**Status codes:**

- `200`: Recommendation returned.
- `422`: Query validation failed.
- `500`: Snapshot generation failed.

**Example response excerpt:**

```json
{
  "probability_score": 0.22,
  "capacity_risk_percent": 22.0,
  "risk_level": "LOW",
  "capacity_status": "Watch",
  "forecast_demand_30m": 1190.0,
  "forecast_demand_60m": 1200.0,
  "factors": ["<evidence>"],
  "reason": "<summary>",
  "recommendation": "MONITOR CONDITIONS",
  "policy_status": "PROTOTYPE_UNCONFIRMED"
}
```

The values are illustrative.

**Source:** `backend/app/api/recommendations.py`,
`backend/app/schemas/recommendation.py`

**Dependencies:** Full dashboard service chain.

**Caching:** Same dependency caches as dashboard snapshot.

## 11. Storm Tracking

### `GET /api/v1/storm/tracking`

**Purpose:** Return National Hurricane Center current storm metadata.

**Authentication:** None.

**Query parameters:**

| Name | Type | Default | Purpose |
| --- | --- | --- | --- |
| `force_refresh` | Boolean | `false` | Bypass the successful-response cache |

**Request body:** None.

**Response schema: `StormTrackingResponse`**

| Field | Type |
| --- | --- |
| `source_url` | string |
| `status` | string |
| `fetched_at` | date-time or null |
| `message` | string or null |
| `active_storms` | array of `StormSystemResponse` |

Storm items can include identifier, name, basin, classification, intensity,
pressure, location, movement, update time, and advisory links.

**Status codes:**

- `200`: Data or a normalized no-storm response returned.
- `422`: Query validation failed.
- `500`: Source retrieval failed with no usable response.

**Example response:**

```json
{
  "source_url": "https://www.nhc.noaa.gov/CurrentStorms.json",
  "status": "<status>",
  "fetched_at": "2026-07-27T12:00:00Z",
  "message": "<message-or-null>",
  "active_storms": []
}
```

The timestamp is illustrative.

**Source:** `backend/app/api/storm.py`,
`backend/app/schemas/storm.py`

**Dependencies:** `StormTrackingService`, NHC source.

**Caching:** Successful response cache. Default time-to-live is 900 seconds.

## 12. Replay Status

### `GET /api/v1/replay/status`

**Purpose:** Return replay boundaries, cursor, rate, and progress.

**Authentication:** None.

**Parameters:** None.

**Request body:** None.

**Response schema: `ReplayStatusResponse`**

Required fields are `dataset_label`, `dataset_start`, `dataset_end`,
`replay_start`, `replay_end`, `cursor_at`, `is_playing`, `step_minutes`,
`speed_multiplier`, `progress_percent`, `revealed_records`,
`total_replay_records`, and `source`.

`mode` is `historical_replay`, `simulation`, or `live_read_only`.

**Status codes:**

- `200`: Replay status returned.
- `500`: Replay database state is unavailable.

**Example response excerpt:**

```json
{
  "mode": "historical_replay",
  "dataset_label": "<label>",
  "cursor_at": "2026-06-20T02:00:00-04:00",
  "is_playing": false,
  "step_minutes": 60,
  "speed_multiplier": 3600.0,
  "progress_percent": 50.0,
  "revealed_records": 360,
  "total_replay_records": 720,
  "source": "<source>",
  "clock_aligned": false
}
```

The values are illustrative.

**Source:** `backend/app/api/replay.py`,
`backend/app/schemas/replay.py`

**Dependencies:** `DemoReplayService`, replay tables.

**Caching:** Replay state is stored in the database. Forecast evidence also
uses an in-process cache keyed by cursor and source signature.

## 13. Replay Control

### `POST /api/v1/replay/control`

**Purpose:** Change the application replay cursor.

**Authentication:** None. This is a security gap.

**Parameters:** None.

**Request schema: `ReplayControlRequest`**

| Field | Type | Rule |
| --- | --- | --- |
| `action` | string | `play`, `pause`, `reset`, `step`, `configure`, or `seek` |
| `step_minutes` | integer or null | 15 through 1440 |
| `speed_multiplier` | number or null | 1 through 86400 |
| `target_date` | date or null | Required for `seek` |
| `target_hour` | integer or null | 0 through 23 |

**Response schema:** `ReplayStatusResponse`.

**Status codes:**

- `200`: Replay state changed.
- `422`: Request validation failed, date is incomplete, or date is outside the
  replay window.
- `503`: No complete five-tag June replay day exists.
- `500`: Replay state update failed.

**Example request:**

```json
{
  "action": "seek",
  "target_date": "2026-06-20",
  "target_hour": 2
}
```

**Example response:** Same shape as `GET /api/v1/replay/status`.

**Source:** `backend/app/api/replay.py`,
`backend/app/schemas/replay.py`

**Dependencies:** `DemoReplayService`, replay availability service, database.

**Caching:** State is committed to the database. Cursor changes produce a new
forecast cache key.

## 14. Capacity Plan Evaluation

### `POST /api/v1/capacity-plan/evaluate`

**Purpose:** Evaluate an advisory aggregate start plan against one snapshot.

**Authentication:** None. This is a security gap.

**Request schema: `CapacityPlanEvaluateRequest`**

| Field | Type | Rule |
| --- | --- | --- |
| `snapshot_id` | string | 1 through 64 characters |
| `actions` | array | Defaults to empty |

Each `CapacityStartActionRequest` contains:

| Field | Type | Rule |
| --- | --- | --- |
| `block_id` | string | 1 through 100 characters |
| `count` | integer | 1 through 100 |
| `start_at` | date-time or null | Optional |

**Response schema: `CapacityPlanResponse`**

The response includes:

- Snapshot and availability status.
- Advisory-only notice.
- Machine suggestion and basis.
- Current TRA evidence.
- Required reserve and target probability.
- Baseline and post-plan peak risk.
- Unprotected horizon.
- Block definitions.
- Recommended and evaluated actions.
- Per-horizon capacity profile.
- Configuration status and warnings.

**Status codes:**

- `200`: Plan evaluated.
- `404`: Snapshot context is not present.
- `409`: Snapshot context expired.
- `422`: Request or action is invalid.
- `500`: Unhandled planner failure.

**Example request:**

```json
{
  "snapshot_id": "<snapshot-id>",
  "actions": [
    {
      "block_id": "small-fast-start",
      "count": 1,
      "start_at": "2026-06-20T02:00:00-04:00"
    }
  ]
}
```

**Example response excerpt:**

```json
{
  "snapshot_id": "<snapshot-id>",
  "status": "AVAILABLE",
  "advisory_only": true,
  "advisory_notice": "ADVISORY ONLY - MANUAL OPERATOR ACTION REQUIRED",
  "system_suggestion": "<suggestion>",
  "current_tra_source": "<source>",
  "current_tra_quality_status": "<quality>",
  "required_reserve_mw": 30.0,
  "target_risk_probability": 0.2,
  "baseline_peak_risk_percent": 22.0,
  "post_plan_peak_risk_percent": 18.0,
  "risk_reduction_percentage_points": 4.0,
  "profile": []
}
```

The values are illustrative and use prototype policy defaults.

**Source:** `backend/app/api/capacity_plan.py`,
`backend/app/schemas/capacity_plan.py`

**Dependencies:** In-process capacity-plan context repository and risk
calculations.

**Caching:** Snapshot contexts live in process memory. Default time-to-live is
900 seconds. This design is not safe for independent multi-worker processes.

## 15. Live SCADA Experiment Status

### `GET /api/v1/experiments/live-scada-snapshot/status`

**Purpose:** Report isolated experiment configuration.

**Authentication:** None.

**Parameters and request body:** None.

**Response schema: `LiveScadaExperimentStatus`**

Fields are `branch`, `enabled`, `configured_source`, `source_path`,
`latest_session_id`, `latest_available_timestamp`, and `message`.

**Status codes:**

- `200`: Status returned.
- `500`: Session repository failure.

**Example response:**

```json
{
  "branch": "experiment/live-scada-snapshot",
  "enabled": true,
  "configured_source": false,
  "source_path": null,
  "latest_session_id": null,
  "latest_available_timestamp": null,
  "message": "<status-message>"
}
```

**Source:** `backend/app/api/live_scada_experiment.py`

**Dependencies:** Experiment settings and file repository.

**Caching:** No response cache.

## 16. Latest Live SCADA Experiment Session

### `GET /api/v1/experiments/live-scada-snapshot/sessions/latest`

**Purpose:** Return the latest isolated static-snapshot experiment.

**Authentication:** None.

**Parameters and request body:** None.

**Response schema:** `LiveScadaTestSession`. See section 19.

**Status codes:**

- `200`: Session returned.
- `404`: No experiment session exists.
- `500`: Session file cannot be read.

**Example request:**

```http
GET /api/v1/experiments/live-scada-snapshot/sessions/latest
```

**Example response:** See the `LiveScadaTestSession` shape in section 19.

**Source:** `backend/app/api/live_scada_experiment.py`

**Dependencies:** Isolated experiment session repository.

**Caching:** No response cache. The session is read from isolated storage.

## 17. Run Configured Live SCADA Experiment

### `POST /api/v1/experiments/live-scada-snapshot/sessions/run`

**Purpose:** Evaluate `LIVE_SCADA_SNAPSHOT_PATH` as an immutable test source.

**Authentication:** None. This is a security gap.

**Query parameters:**

| Name | Type | Default | Rule |
| --- | --- | --- | --- |
| `use_weather` | Boolean | `true` | Apply weather when supported |
| `evaluation_mode` | string | `LATEST_AS_LIVE` | Service supports `LATEST_AS_LIVE` and `HOLDOUT_REPLAY` |
| `holdout_hours` | integer | `6` | 1 through 24 |

**Request body:** None.

**Response schema:** `LiveScadaTestSession`.

**Status codes:**

- `200`: Session completed.
- `409`: `LIVE_SCADA_SNAPSHOT_PATH` is not configured.
- `422`: File, parsing, alignment, holdout, or model validation failed.
- `500`: Unhandled experiment failure.

**Example request:**

```http
POST /api/v1/experiments/live-scada-snapshot/sessions/run?use_weather=true&evaluation_mode=HOLDOUT_REPLAY&holdout_hours=6
```

**Source:** `backend/app/api/live_scada_experiment.py`

**Dependencies:** Snapshot provider, feature service, frozen model service,
weather service, experiment repository.

**Caching:** No API response cache. The completed session and weather snapshot
are saved for reproducibility.

## 18. Upload Live SCADA Experiment Source

### `POST /api/v1/experiments/live-scada-snapshot/sessions/upload`

**Purpose:** Stage, evaluate, archive, and remove one uploaded experiment
source.

**Authentication:** None. This is a production-blocking gap.

**Request media type:** `multipart/form-data`.

**Request schema:**

| Field | Type | Required | Rule |
| --- | --- | --- | --- |
| `file` | binary file | Yes | `.xlsx`, `.csv`, or `.zip` |
| `use_weather` | Boolean | No | Default `true` |
| `evaluation_mode` | string | No | Default `LATEST_AS_LIVE` |
| `holdout_hours` | integer | No | 1 through 24, default 6 |

**Response schema:** `LiveScadaTestSession`.

**Status codes:**

- `200`: Session completed.
- `413`: Upload exceeds `LIVE_SCADA_UPLOAD_MAX_BYTES`.
- `415`: File extension is unsupported.
- `422`: File is empty or parsing, alignment, model, or storage validation
  failed.
- `500`: Unhandled upload failure.

**Example request:**

```powershell
curl.exe -X POST `
  -F "file=@C:\data\snapshot.xlsx" `
  -F "use_weather=true" `
  -F "evaluation_mode=HOLDOUT_REPLAY" `
  -F "holdout_hours=6" `
  http://localhost:8000/api/v1/experiments/live-scada-snapshot/sessions/upload
```

**Source:** `backend/app/api/live_scada_experiment.py`

**Dependencies:** Upload directory, experiment services, frozen model
artifact, optional weather sources.

**Caching:** No response cache. The temporary upload is deleted in `finally`.
An immutable source copy and session evidence are stored in the session root.

## 19. Live SCADA Session Response

`LiveScadaTestSession` contains:

| Field | Type | Purpose |
| --- | --- | --- |
| `schema_version` | string | Session contract version |
| `session_id` | string | Unique session identifier |
| `experiment_label` | string | Experimental label |
| `advisory_notice` | string | Read-only warning |
| `created_at` | date-time | Session creation time |
| `source` | `SnapshotImportSummary` | Source hash, range, quality, evidence, and hourly series |
| `inference_snapshot` | `SnapshotHourlyPoint` or null | As-of model boundary |
| `evaluation` | `LiveScadaEvaluationContext` or null | Latest-as-live or holdout setup |
| `accuracy` | `ForecastAccuracySummary` | Available or pending scoring |
| `model` | `FrozenModelMetadata` | Model identity and leakage claims |
| `weather` | `ExperimentWeatherSnapshot` | Saved weather response and hash |
| `model_inputs` | array of objects | Inference features |
| `forecasts` | array of `ExperimentalForecastPoint` | Model forecasts |
| `reference_forecasts` | array of `ExperimentalForecastPoint` | Non-primary comparisons |
| `risk` | array of `ExperimentalRiskPoint` | Per-horizon risk |
| `validation_warnings` | array of strings | Quality warnings |
| `processing_metadata` | object | Processing evidence |
| `artifacts` | `ExperimentalSessionArtifacts` or null | Stored report paths |

This experiment does not add its source to the training or validation set.

## 20. API Security and Ownership Gaps

Before an operational deployment:

1. Add authentication.
2. Add role-based authorization.
3. Restrict replay control.
4. Restrict capacity-plan evaluation.
5. Restrict SCADA uploads.
6. Add upload content scanning.
7. Add request size enforcement at the reverse proxy.
8. Add rate limits.
9. Put the API behind TLS.
10. Review OpenAPI exposure.
11. Add immutable audit events for state-changing application actions.
12. Keep all SCADA and historian paths read-only.
