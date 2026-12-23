# Live SCADA API

WGDSS collects five system readings from a SCADA API export: demand, spinning
reserve, available capacity, online capacity and temperature. It only reads. The
client can send nothing but GET requests, and WGDSS has no control functions.

**Status:** built and tested against WGDSS's own simulator. T&TEC has not yet
supplied its API details, so no real connection has been made. The layout below
is a neutral default, not an AspenTech OSI interface.

## How it works

1. The collector asks for everything since its last successful read.
2. Every reading is stored unchanged in `telemetry_raw`.
3. Readings are judged and copied to `telemetry_clean`, with reasons.
4. Finished hours are averaged into `telemetry_hourly`.

After an outage or restart it resumes where it stopped, going back up to
`SCADA_API_MAX_BACKFILL_HOURS` (one week). Every 30 minutes it asks again for
hours still missing from the last day.

## Default request and response

```
GET <SCADA_API_URL>?tags=TAG1,TAG2&start=2026-06-01T12:00:00Z&end=2026-06-01T12:05:00Z
```

```json
{
  "readings": [
    {"tag": "PTL132 GENERATION TOTALS", "timestamp": "2026-06-01T12:00:00Z",
     "value": 1218.4, "quality": "Good", "unit": "MW"}
  ],
  "next_cursor": null
}
```

A different layout needs settings, not code: `SCADA_API_PARAM_*` renames request
parameters, `SCADA_API_FIELD_*`, `SCADA_API_RECORDS_PATH` and
`SCADA_API_NEXT_CURSOR_PATH` locate response values. Dots reach nested values,
as in `data.items`. Times may be ISO text or epoch seconds or milliseconds. Text
without an offset is read in `SCADA_API_TIMEZONE`.

## Main settings

Set these in `backend/.env`. Never commit real credentials.

| Setting | Meaning |
|---|---|
| `SCADA_API_ENABLED` | Turns collection on |
| `SCADA_API_URL` | Full address; must be https unless it is this computer |
| `SCADA_API_AUTH_MODE` | `none`, `bearer`, `api_key` or `basic` |
| `SCADA_API_TOKEN`, `SCADA_API_KEY_HEADER` | For `bearer` and `api_key` |
| `SCADA_API_USERNAME`, `SCADA_API_PASSWORD` | For `basic` |
| `SCADA_API_CA_CERT_PATH` | T&TEC's own certificate authority, if used |
| `SCADA_API_TAG_MAP_JSON` | `{"current_demand_mw": "TAG", ...}` if tags differ |
| `SCADA_API_POLL_SECONDS` | How often to ask |
| `TELEMETRY_MAX_GAP_MINUTES` | Longest gap joined by a straight line. Must exceed the API's reading interval |

## Cleaning rules

These are engineering defaults that T&TEC should confirm. Change them with
`TELEMETRY_RULES_JSON`.

| Situation | Result |
|---|---|
| No value, bad quality, impossible value or future time | Rejected |
| One reading jumps and the next returns | Rejected as a spike |
| A jump that the next reading confirms | Kept, marked `level_shift` |
| A jump with nothing after it yet | Held back until the next reading |
| Exactly the same value for too long | Repeats rejected as `stuck` |
| Quality code WGDSS does not recognise | Used, marked `UNCERTAIN` |
| Unit is kW, GW or °F | Converted |
| Unit is anything else unexpected | Rejected |

A real blackout is therefore kept, while a single false zero is removed. If the
API sends a reading only when a value changes, tell the WGDSS maintainer: the
frozen-sensor and freshness limits would need adjusting.

An hourly mean needs readings covering 90% of the hour. Otherwise it stays empty.

## Data state

| State | Meaning |
|---|---|
| `LIVE` | All grid readings are at most 3 minutes old |
| `DELAYED` | A grid reading is late, or its newest value is not trusted yet |
| `REPLAY` | Demand is over 15 minutes old. Nothing may be shown as current |

`GET /api/v1/telemetry/status` reports the state, each reading's age, collector
errors and missing hours. `GET /api/v1/telemetry/readings` lists cleaned readings
with the reason for every rejection.

## Trying it without T&TEC

From `backend`, start the simulator:

```
python scripts/run_scada_simulator.py --port 8100
```

Then put these in `backend/.env`, one per line, and start WGDSS:

```
SCADA_API_ENABLED=true
SCADA_API_URL=http://127.0.0.1:8100/readings
SCADA_API_AUTH_MODE=bearer
SCADA_API_TOKEN=simulator-only
DATABASE_URL=sqlite:///./wgdss-simulator.db
FORECAST_MODEL_DIR=var/forecast-simulator
```

The simulator marks every answer, so WGDSS labels its readings as simulated and
refuses to mix them with real ones in one database.

`POST /faults` on the simulator creates outages, delays, spikes, frozen sensors
and bad quality.

## Loading history

SCADA trend exports (CSV, or a ZIP of them) can be loaded on the System tab. The
command line also takes data stored by version 1, or a plain hourly file:

```
python scripts/import_telemetry_history.py --from-scada-imports
python scripts/import_telemetry_history.py --csv hourly.csv
```

The CSV needs `ts` (hour start, Trinidad time) and any of `demand`, `temp`,
`spin`, `available`, `online`. Imports never replace hours collected live.
