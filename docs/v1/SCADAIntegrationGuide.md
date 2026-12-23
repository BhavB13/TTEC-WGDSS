# SCADA Integration Guide

## 1. Purpose

This guide defines the read-only Supervisory Control and Data Acquisition
(SCADA) integration boundary for WGDSS.

WGDSS is an advisory system.

WGDSS must not write to SCADA, a historian, or generation equipment.

The source code is the primary source of truth.

## 2. Status

| Function | Status | Repository location |
| --- | --- | --- |
| Historical CSV and ZIP import | Implemented | `backend/app/services/scada_import_service.py` and `scada_archive_service.py` |
| Raw interval storage | Implemented | `backend/app/models/scada.py` |
| Hourly interval alignment | Implemented | `backend/app/services/scada_snapshot_service.py` |
| Source reconciliation | Implemented | `backend/app/services/scada_alignment_service.py` |
| Historical replay | Implemented | `backend/app/services/scada_replay_forecast_service.py` |
| Periodic file export intake | Partially implemented | `backend/app/services/scada_batch_ingestion_service.py` |
| Batch grid provider | Implemented for imported files | `backend/app/providers/batch_scada_grid_provider.py` |
| Immutable snapshot test | Implemented for files | `backend/app/providers/excel_snapshot_scada_provider.py` |
| Live SCADA transport | Proposed | No transport exists |
| Live SCADA API collection | Implemented, not yet connected | `backend/app/telemetry/`, [LiveScadaApi.md](LiveScadaApi.md) |
| Generator control | Not implemented | Outside WGDSS scope |

The file workflows do not create a continuous SCADA connection.

`GRID_PROVIDER=scada` fails closed.

`GRID_PROVIDER=historian` also fails closed until an approved transport exists.

## 3. Read-Only Live-Data Flow

The production flow must use these steps:

1. SCADA or the approved historian provides records.
2. A read-only integration service retrieves the records.
3. The service validates timestamps, values, units, and quality.
4. The service maps the records to the WGDSS schema.
5. The service stores validated data in a staging layer.
6. WGDSS uses accepted data for forecasting.
7. The risk and suggestion layers create advisory outputs.
8. The dashboard shows source freshness and quality.

```mermaid
flowchart LR
    Source["SCADA or Approved Historian"]
    Boundary["Approved Read-Only Interface"]
    Adapter["WGDSS Integration Service"]
    Validate["Validate Time, Value, Unit, and Quality"]
    Stage["SCADA Staging Layer"]
    Forecast["Demand Forecast"]
    Risk["Risk and Suggestion"]
    UI["Dashboard Freshness and Quality"]

    Source --> Boundary
    Boundary --> Adapter
    Adapter --> Validate
    Validate --> Stage
    Stage --> Forecast
    Forecast --> Risk
    Risk --> UI
    Adapter --x|"no write path"| Source
    UI --x|"no control path"| Source
```

The browser must not connect to SCADA or the historian.

## 4. Current File Contract

### 4.1 Source columns

The implemented importer expects these columns:

1. `Pen Index`
2. `Name`
3. `Start Time`
4. `End Time`
5. `Min Time`
6. `Min Value`
7. `Max Time`
8. `Max Value`
9. `Avg Value`
10. `Quality`

WGDSS uses `Avg Value` as the interval value.

WGDSS preserves the interval minimum and maximum for audit.

### 4.2 Known source tags

| Source tag | Current WGDSS mapping | Status |
| --- | --- | --- |
| `PTL132 GENERATION TOTALS` | `current_demand_mw` compatibility field | Requires confirmation |
| `MHO132 AVERAGE AMBIENT TEMPERATURE` | `temperature_c` | Requires confirmation |
| `GSYS SYSTEM_CORRECTED_SPIN_TOTAL` | `spinning_reserve_mw` | Requires confirmation |
| `GSYS SYSTEM_AVAIL_TOTAL` | `available_capacity_mw` | Requires confirmation |
| `GSYS SYSTEM_ONLN_TOTAL` | `online_capacity_mw` | Requires confirmation |

Do not map another source tag by name alone.

See [DataDictionary.md](DataDictionary.md).

## 5. Canonical SCADA Input Schema

### 5.1 Implemented raw record

| Field | Type | Required | Rule | Status |
| --- | --- | --- | --- | --- |
| `source_system` | Text | Yes | Preserve the approved source name | Implemented |
| `source_provider` | Text | Yes | Identify the intake method | Implemented |
| `source_filename` | Text | For file intake | Preserve the source file name | Implemented |
| `pen_index` | Integer | For current export | Preserve the source value | Implemented |
| `tag_name` | Text | Yes | Preserve the exact source tag | Implemented |
| `source_tag_raw` | Text | No | Preserve source spacing and text | Implemented |
| `canonical_variable` | Text | No | Use the approved mapping registry | Implemented |
| `start_time` | Date-time | Yes | Use a timezone-aware source time | Implemented |
| `end_time` | Date-time | Required for intervals | Must be after `start_time` | Implemented |
| `min_time` | Date-time | No | Must fall in the interval when present | Implemented |
| `min_value` | Number | No | Preserve the source value | Implemented |
| `max_time` | Date-time | No | Must fall in the interval when present | Implemented |
| `max_value` | Number | No | Preserve the source value | Implemented |
| `avg_value` | Number | Yes for interval summaries | Must be finite | Implemented |
| `quality` | Text | Yes | Preserve the raw source value | Implemented |
| `normalized_quality` | Text | Yes | Apply the approved quality map | Implemented with provisional map |
| `source_timezone` | Text | Yes | Current export uses `America/Port_of_Spain` | Implemented; source semantics require confirmation |
| `interval_seconds` | Integer | No | Derive from the interval | Implemented |
| `engineering_unit` | Text | Required for production | Use source metadata | Implemented field; current value is not supplied |
| `aggregation` | Text | Yes | Current export is `interval_summary` | Implemented |
| `anomaly_flags` | List | Yes | Preserve all validation findings | Implemented |
| `record_hash` | Text | Yes | Use stable content identity | Implemented |
| `source_metadata` | Object | Yes | Preserve mapping and source evidence | Implemented |
| `created_at` | Date-time | Yes | Record WGDSS ingestion time | Implemented |

### 5.2 Proposed live envelope

A live adapter should also provide these fields:

| Field | Purpose | Status |
| --- | --- | --- |
| `source_record_id` | Identify a source event or revision | Proposed |
| `observed_at` | Identify an instantaneous observation time | Proposed |
| `available_at` | Show when WGDSS could first use the value | Implemented for hourly snapshots; proposed for raw live records |
| `received_at` | Show when the adapter received the value | Proposed for raw live records |
| `value_mode` | Identify recorded, interpolated, or summary data | Proposed |
| `revision_id` | Identify a revised source value | Proposed |
| `is_backfill` | Identify a delayed historical delivery | Proposed |
| `connector_instance` | Identify the adapter instance | Proposed |

The approved interface determines which fields exist at source.

## 6. Example Records

### 6.1 Example source payload

This example uses placeholders.

```json
{
  "Pen Index": "<SOURCE_INDEX>",
  "Name": "<APPROVED_SOURCE_TAG>",
  "Start Time": "<ISO-8601_INTERVAL_START>",
  "End Time": "<ISO-8601_INTERVAL_END>",
  "Min Time": "<ISO-8601_MINIMUM_TIME>",
  "Min Value": "<SOURCE_MINIMUM>",
  "Max Time": "<ISO-8601_MAXIMUM_TIME>",
  "Max Value": "<SOURCE_MAXIMUM>",
  "Avg Value": "<SOURCE_AVERAGE>",
  "Quality": "<SOURCE_QUALITY>"
}
```

### 6.2 Example normalized record

```json
{
  "source_system": "<APPROVED_SOURCE_SYSTEM>",
  "source_provider": "<APPROVED_READ_ONLY_METHOD>",
  "tag_name": "<APPROVED_SOURCE_TAG>",
  "canonical_variable": "<APPROVED_WGDSS_FIELD>",
  "start_time": "<ISO-8601_INTERVAL_START_WITH_OFFSET>",
  "end_time": "<ISO-8601_INTERVAL_END_WITH_OFFSET>",
  "avg_value": "<FINITE_NUMBER>",
  "quality": "<SOURCE_QUALITY>",
  "normalized_quality": "<APPROVED_NORMALIZED_QUALITY>",
  "source_timezone": "<APPROVED_SOURCE_TIMEZONE>",
  "engineering_unit": "<APPROVED_UNIT>",
  "aggregation": "interval_summary",
  "anomaly_flags": [],
  "record_hash": "<SHA-256_RECORD_HASH>",
  "source_metadata": {
    "mapping_version": "<APPROVED_MAPPING_VERSION>"
  }
}
```

Do not replace a placeholder until the data owner confirms the value.

## 7. Integration Option Comparison

No option in this section is selected.

T&TEC OT, OSI, cybersecurity, and data owners must approve the option.

### 7.1 PI Web API

| Item | Proposed treatment |
| --- | --- |
| Required infrastructure | Approved PI Web API service, network route, Domain Name System entry, and WGDSS connector host |
| Authentication | Approved service identity and method; value requires confirmation |
| Read-only permissions | Read access to approved points or Asset Framework attributes only |
| Polling or subscription | Poll in bounded time windows; subscription capability requires product and version confirmation |
| Data format | Structured web response; exact schema requires confirmation |
| Timestamp handling | Request explicit time bounds and preserve returned timestamps and offsets |
| Quality handling | Preserve returned status and map it through an approved policy |
| Failure handling | Use timeout, bounded retry, circuit breaker, and source watermark |
| Security | Use approved Transport Layer Security (TLS), certificate trust, allowlists, and secret storage |
| Advantages | Vendor interface can provide point and Asset Framework access through one boundary |
| Limitations | Product version, query limits, response semantics, and authentication are unknown |

### 7.2 PI Asset Framework

PI Asset Framework provides a semantic model.

It is not by itself a WGDSS network transport.

| Item | Proposed treatment |
| --- | --- |
| Required infrastructure | Approved Asset Framework model plus an approved access interface |
| Authentication | Approved read-only service identity |
| Read-only permissions | Read approved elements, attributes, and referenced data only |
| Polling or subscription | Use the approved access interface; method requires confirmation |
| Data format | Element and attribute metadata with referenced values |
| Timestamp handling | Preserve value time and retrieval time |
| Quality handling | Preserve the quality returned by the underlying data reference |
| Failure handling | Detect missing elements, changed paths, and unavailable references |
| Security | Restrict the identity to approved database and element scopes |
| Advantages | Stable business names can reduce dependence on raw point names |
| Limitations | Attribute ownership, hierarchy, data references, and change control are unknown |

### 7.3 PI SQL

| Item | Proposed treatment |
| --- | --- |
| Required infrastructure | Approved PI SQL product, driver, query boundary, and connector host |
| Authentication | Approved database or integrated service identity |
| Read-only permissions | `SELECT` access to approved views only |
| Polling or subscription | Poll bounded timestamp ranges; do not use unbounded queries |
| Data format | Relational rows |
| Timestamp handling | Filter by explicit source time and preserve offsets |
| Quality handling | Select raw status fields when the approved view exposes them |
| Failure handling | Use query timeout, bounded retry, watermark, and transaction-safe staging |
| Security | Use encrypted transport where supported and restrict queries and network routes |
| Advantages | Relational access supports controlled batch queries |
| Limitations | Exact PI SQL product, schema, driver, and query behavior require confirmation |

### 7.4 OPC UA

| Item | Proposed treatment |
| --- | --- |
| Required infrastructure | Approved Open Platform Communications Unified Architecture (OPC UA) server or gateway and connector host |
| Authentication | Approved application certificate and service identity |
| Read-only permissions | Read and subscribe to approved nodes only |
| Polling or subscription | Prefer monitored items when approved; bounded polling is an alternative |
| Data format | Typed node values with source and server timestamps |
| Timestamp handling | Preserve source timestamp, server timestamp, and receive time |
| Quality handling | Preserve the complete source status before normalization |
| Failure handling | Detect session loss, sequence gaps, revised values, and reconnect state |
| Security | Use approved security policy, certificates, trust lists, and network allowlists |
| Advantages | Supports typed values and subscriptions |
| Limitations | Node identifiers, namespace, security profile, sampling, and queue rules are unknown |

### 7.5 REST API

| Item | Proposed treatment |
| --- | --- |
| Required infrastructure | Approved read-only application programming interface (API) and connector route |
| Authentication | Approved token, certificate, or service identity |
| Read-only permissions | Permit approved `GET` operations only |
| Polling or subscription | Poll with a cursor or time watermark; webhooks require separate approval |
| Data format | Versioned structured payload |
| Timestamp handling | Require explicit ISO-8601 timestamps and source timezone semantics |
| Quality handling | Require a raw quality field and documented mapping |
| Failure handling | Handle status codes, pagination, rate limits, timeout, and partial response |
| Security | Use TLS, secret storage, endpoint allowlists, and response-size limits |
| Advantages | A narrow utility-owned contract can isolate WGDSS from historian details |
| Limitations | No approved contract, endpoint, service level, or schema exists |

### 7.6 Database view

| Item | Proposed treatment |
| --- | --- |
| Required infrastructure | Approved replicated database or reporting view |
| Authentication | Dedicated database service identity |
| Read-only permissions | `SELECT` on named views only |
| Polling or subscription | Poll by source timestamp and stable key |
| Data format | Relational rows |
| Timestamp handling | Store timezone-aware values and use an ordered watermark |
| Quality handling | Include raw quality, unit, source time, and revision fields in the view |
| Failure handling | Use timeout, bounded retry, transaction isolation, and last complete watermark |
| Security | Do not connect WGDSS directly to a control database; use an approved reporting boundary |
| Advantages | Simple staging and reconciliation |
| Limitations | View ownership, latency, retention, revision rules, and high availability are unknown |

### 7.7 Message queue

| Item | Proposed treatment |
| --- | --- |
| Required infrastructure | Approved broker, source publisher, topic or queue, and WGDSS consumer |
| Authentication | Approved consumer identity and broker certificate |
| Read-only permissions | Consume approved telemetry topics only |
| Polling or subscription | Use a durable consumer with an approved delivery policy |
| Data format | Versioned event envelope |
| Timestamp handling | Preserve event time, publish time, receive time, and sequence |
| Quality handling | Include raw quality and unit in each event |
| Failure handling | Use idempotent processing, dead-letter handling, replay limits, and lag monitoring |
| Security | Restrict topic access, encrypt transport, and protect broker credentials |
| Advantages | Supports decoupled near-real-time delivery and replay |
| Limitations | Broker type, delivery guarantee, ordering, retention, and schema registry are unknown |

### 7.8 Approved file export

| Item | Current or proposed treatment |
| --- | --- |
| Required infrastructure | Approved export process and protected transfer or staging directory |
| Authentication | Operating-system and transfer-service identity |
| Read-only permissions | WGDSS reads completed files and does not alter the source |
| Polling or subscription | Poll for stable files; current batch service uses this method |
| Data format | Current CSV and ZIP contract; Excel is supported in the isolated test |
| Timestamp handling | Parse source intervals in `America/Port_of_Spain`; confirm source semantics |
| Quality handling | Preserve raw quality and apply the configured provisional map |
| Failure handling | Use file stability checks, hashes, idempotent import, quarantine, and watermark |
| Security | Use approved transfer, file access controls, malware scanning, and retention |
| Advantages | Closest option to the implemented and tested code |
| Limitations | Batch latency, transfer gaps, partial files, and manual process risk |

## 8. Time Alignment and Record Handling

### 8.1 Irregular sampling intervals

WGDSS preserves raw intervals.

The implemented hourly builder uses duration-weighted interval overlap.

It does not join source rows by row number.

It does not require a source row at the top of each hour.

### 8.2 Nearest-time matching

Do not use nearest-time matching for interval summaries.

Use interval overlap when start and end times exist.

For an approved instantaneous source:

1. Define a maximum match tolerance.
2. Select only records at or before the forecast issue time.
3. Prefer the closest accepted record within the tolerance.
4. Preserve the source time and match offset.
5. Mark the field missing when no accepted record exists.

The maximum match tolerance requires confirmation.

### 8.3 Duplicate records

The implemented file path uses:

- A SHA-256 source-file hash.
- A stable source-record hash.
- An in-memory exact-row check.
- A unique database index on `record_hash`.

A live adapter must also use a stable source identifier or equivalent record
identity.

Do not silently average exact duplicates.

### 8.4 Missing records

Record the missing field.

Do not replace missing live telemetry with mock data.

Mark a derived snapshot as degraded when required coverage is insufficient.

### 8.5 Late records

Store the source time and `available_at` time.

Do not use a late record in a forecast that was issued before the record became
available.

### 8.6 Backfills

Write backfilled data as a new audited ingestion event.

Rebuild affected derived snapshots in a controlled job.

Do not change an already issued forecast result.

Mark the record as backfill when the live schema supports this field.

### 8.7 Invalid quality values

Preserve the raw quality text.

Map it only through an approved mapping table.

Current defaults are provisional:

| Raw value | Current normalized value | Status |
| --- | --- | --- |
| `Good` | `good` | Implemented, requires confirmation |
| `Questionable` | `uncertain` | Implemented, requires confirmation |
| `Other` | `unknown` | Implemented, requires confirmation |
| Blank or unrecognized | `unknown` | Implemented |

Do not assume `Other` means bad.

### 8.8 Stale data

Compare the current time with the source watermark and per-field time.

When a required field is stale:

1. Mark the field stale.
2. Mark dependent risk evidence unavailable or degraded.
3. Show the source age.
4. Keep the last value only for display when approved.
5. Do not label the value live.

`HISTORIAN_STALE_AFTER_SECONDS` is a prototype setting.

T&TEC must approve the production limit.

### 8.9 Unit conversion

Preserve the source value and source unit.

Apply a versioned conversion only after the source unit is confirmed.

Store the normalized unit and conversion identifier.

Reject a record when the unit conflicts with the approved mapping.

### 8.10 Retry logic

Use bounded retry for transient faults only.

Use backoff and jitter.

Do not retry authentication, authorization, schema, or unit errors without a
configuration change.

Use a circuit breaker after repeated connection failures.

Exact counts and delays require platform approval.

### 8.11 Offline fallback

When the live source fails:

1. Show `DATA UNAVAILABLE` or the approved degraded state.
2. Show the last accepted watermark.
3. Keep historical replay separate.
4. Do not substitute `MockGridProvider`.
5. Do not present a file replay as live telemetry.

An approved file export can be a separate recovery source.

The dashboard must label it as a batch source.

### 8.12 Audit logging

Log:

- Connector instance.
- Request or batch identifier.
- Source watermark.
- Read time range.
- Record counts.
- Duplicate counts.
- Missing fields.
- Quality counts.
- Unit conflicts.
- Retry and circuit state.
- Import hash.
- Mapping version.
- Result status.

Do not log credentials or private keys.

### 8.13 Monitoring

Monitor:

- Connector health.
- Authentication failures.
- Certificate expiry.
- Source age.
- Per-tag age.
- Consumer or query lag.
- Record rate.
- Missing-tag count.
- Rejected-row count.
- Quality distribution.
- Unit mismatch count.
- Retry count.
- Staging backlog.
- Forecast availability.

Alert limits require confirmation.

## 9. Staging and Forecast Use

The staging process must:

1. Store the immutable raw record.
2. Store the source and mapping provenance.
3. Normalize time and quality.
4. Validate required fields.
5. Build aligned snapshots.
6. Set `available_at` from the latest contributing evidence.
7. Expose only quality-accepted snapshots to forecasting.

The forecast service must not use data that was unavailable at issue time.

The risk service must fail safely when current Total Running Availability (TRA)
is missing, stale, or rejected.

Corrected System Spin remains a separate SCADA value.

## 10. Current Import Procedures

### 10.1 Import one CSV

From `backend`:

```powershell
.\venv\Scripts\python.exe scripts\import_scada_csv.py "<source.csv>"
```

Use reporting limits only when the owner supplies them:

```powershell
.\venv\Scripts\python.exe scripts\import_scada_csv.py "<source.csv>" `
  --reporting-start "<ISO-8601>" `
  --reporting-end "<ISO-8601>"
```

### 10.2 Build hourly snapshots

```powershell
.\venv\Scripts\python.exe scripts\build_scada_snapshots.py
```

For one import:

```powershell
.\venv\Scripts\python.exe scripts\build_scada_snapshots.py --import-run-id <id>
```

### 10.3 Run the replay pipeline

```powershell
.\venv\Scripts\python.exe scripts\run_scada_replay_pipeline.py --help
```

### 10.4 Run batch intake

```powershell
.\venv\Scripts\python.exe scripts\run_scada_batch.py --help
```

Batch settings:

- `SCADA_BATCH_INPUT_DIR`
- `SCADA_BATCH_STATE_PATH`
- `SCADA_BATCH_FILE_STABLE_SECONDS`

### 10.5 Run an isolated snapshot test

```powershell
.\venv\Scripts\python.exe scripts\run_live_scada_snapshot.py "<source>"
```

The snapshot test does not write source rows to the normal WGDSS database.

## 11. Acceptance Tests

### 11.1 Implemented file-path tests

Run:

```powershell
.\venv\Scripts\python.exe -m pytest -q `
  tests/test_scada_import_service.py `
  tests/test_scada_snapshot_service.py `
  tests/test_scada_alignment_service.py `
  tests/test_scada_batch_ingestion_service.py `
  tests/test_batch_scada_grid_provider.py `
  tests/test_excel_snapshot_scada_provider.py `
  tests/test_scada_replay_pipeline.py
```

The current tests cover:

- Required columns.
- Multiple text encodings.
- Duplicate source and row handling.
- Irregular interval alignment.
- Low coverage.
- Invalid intervals.
- Quality filtering.
- Source reconciliation.
- Batch watermark handling.
- Immutable snapshot parsing.

### 11.2 Required live-adapter tests

A production adapter must pass:

1. Read-only permission test.
2. No-write-method inspection.
3. Authentication failure test.
4. Certificate failure test.
5. Network timeout test.
6. Source interruption and recovery test.
7. Pagination or batching test.
8. Duplicate and replay test.
9. Missing-record test.
10. Late-record test.
11. Backfill and revision test.
12. Raw quality preservation test.
13. Approved quality-map test.
14. Unit conflict test.
15. Timezone and offset test.
16. Stale-watermark test.
17. Partial-response test.
18. Forecast cutoff leakage test.
19. Source-to-dashboard reconciliation test.
20. Load and query-limit test.

Use an approved non-production source.

Compare accepted values with an approved operator display.

## 12. Rollback Procedure

### 12.1 Disable a future live adapter

1. Set `HISTORIAN_READ_ONLY_ENABLED=false`.
2. Set `GRID_PROVIDER` to an approved non-live mode.
3. Restart the backend.
4. Verify that the health endpoint reports the selected provider.
5. Verify that the dashboard does not label replay or mock data as live.
6. Preserve connector logs and staging records.
7. Open an incident record.

Do not delete source evidence during rollback.

### 12.2 Roll back a mapping

1. Stop new intake.
2. Record the failed mapping version.
3. Restore the last approved mapping.
4. Quarantine records created with the failed mapping.
5. Rebuild only affected snapshots.
6. Compare rebuilt values with the source.
7. Resume intake after owner approval.

### 12.3 Roll back file intake

1. Stop the batch worker.
2. Preserve the input file and its hash.
3. Identify the import run.
4. Back up the database.
5. Use an approved database rollback procedure.
6. Rebuild affected snapshots.
7. Run reconciliation tests.
8. Restart the worker after approval.

## 13. T&TEC Confirmation Checklist

T&TEC and OSI owners must confirm:

1. Demand source tag and engineering unit.
2. Demand source definition.
3. Total Available source tag and definition.
4. Total Running Availability source tag and definition.
5. Corrected System Spin source tag and definition.
6. Unit-status source tags.
7. Source sampling frequency.
8. Source compression and summary rules.
9. Source timezone and offset behavior.
10. Accepted raw quality values.
11. Raw-to-normalized quality mapping.
12. Stale-data limit.
13. Late and revised value policy.
14. Backfill policy.
15. Reserve policy.
16. Generator capacities.
17. Generator startup times.
18. Approved live interface.
19. Authentication method.
20. Read-only role.
21. Network zone and firewall path.
22. Certificate policy.
23. Query or event limits.
24. Monitoring and alert limits.
25. Retention and audit requirements.
26. Source, mapping, and service owners.

Track these items in
[KnownRisksAndOpenDecisions.md](KnownRisksAndOpenDecisions.md).
