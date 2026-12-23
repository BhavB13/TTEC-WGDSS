# OSI Integration Guide

## 1. Purpose

This guide defines the proposed read-only AspenTech OSI integration for WGDSS.

The exact OSI or AVEVA PI product and version require confirmation.

This guide does not define a production endpoint or credential.

## 2. Status

| Item | Status |
| --- | --- |
| Historical OSI-style trend export intake | Implemented for files |
| OSI source tag registry | Implemented for five export tags; semantics require confirmation |
| Raw quality retention | Implemented |
| Interval-aware hourly alignment | Implemented |
| Live SCADA API client | Implemented, not yet connected; see [LiveScadaApi.md](LiveScadaApi.md) |
| PI Data Archive connector | Not implemented |
| PI Asset Framework connector | Not implemented |
| PI Web API connector | Not implemented |
| PI SQL connector | Not implemented |
| Live OSI credentials or endpoint | Not present |
| OSI write or control function | Not implemented and prohibited |

`backend/app/providers/historian_grid_provider.py` fails closed.

Configuration alone cannot enable an OT connection.

## 3. Read-Only Boundary

WGDSS must read approved data only.

WGDSS must not:

- Write a point value.
- Change a point or attribute configuration.
- Acknowledge an alarm.
- Change a setpoint.
- Start or stop equipment.
- Poll field devices directly.
- expose OSI credentials to the browser.

```mermaid
flowchart LR
    Field["SCADA and Field Systems"]
    Archive["PI Data Archive"]
    AF["PI Asset Framework"]
    Interface["Approved Read-Only Interface"]
    Adapter["Future WGDSS Historian Adapter"]
    Stage["WGDSS SCADA Staging"]
    Services["Forecast, Risk, and Suggestion"]
    UI["Operator Dashboard"]

    Field --> Archive
    Archive --> AF
    Archive --> Interface
    AF --> Interface
    Interface --> Adapter
    Adapter --> Stage
    Stage --> Services
    Services --> UI
    Adapter --x|"no write path"| Archive
    UI --x|"no control path"| Field
```

The exact source topology requires confirmation.

## 4. PI Components

### 4.1 PI Data Archive

PI Data Archive can store time-series values.

The approved implementation must confirm:

- Product and version.
- Source ownership.
- Point inventory.
- Engineering units.
- Source timestamp semantics.
- Compression and exception rules.
- Quality and status representation.
- Retention.
- High-availability behavior.

WGDSS should not connect directly unless T&TEC approves the boundary.

### 4.2 PI Asset Framework

PI Asset Framework can provide a business structure for points and calculated
attributes.

The approved implementation must confirm:

- Asset Framework database.
- Element paths.
- Attribute paths.
- Data references.
- Template ownership.
- Attribute units.
- Calculated attribute behavior.
- Change-control process.

Asset Framework is a semantic layer.

WGDSS still needs an approved access interface.

### 4.3 PI Web API

PI Web API is one possible read interface.

The connector design must confirm:

- Product and version.
- Base endpoint.
- Authentication method.
- Certificate chain.
- Read-only authorization.
- Point or attribute identifiers.
- Request limits.
- Pagination.
- Batch request support.
- Returned timestamp and status fields.
- Timeout and retry policy.

Do not place the endpoint or credential in frontend code.

### 4.4 PI SQL access

PI SQL is one possible relational read interface.

The connector design must confirm:

- Exact PI SQL product.
- Supported driver.
- Approved server.
- Approved views.
- Authentication.
- Encryption.
- Query timeout.
- Row and time-range limits.
- Quality columns.
- Timestamp data types.

Grant `SELECT` on approved objects only.

Do not issue update, insert, delete, or configuration statements.

## 5. Value Retrieval Modes

The adapter must label the retrieval mode.

### 5.1 Recorded values

Recorded values are source events stored by the historian.

Use recorded values when source fidelity is required.

Preserve:

- Source timestamp.
- Source value.
- Raw quality or status.
- Engineering unit.
- Retrieval time.
- Revision evidence when available.

### 5.2 Interpolated values

Interpolated values are calculated between recorded events.

Use them only when the model and data owner approve interpolation.

Label them `interpolated`.

Do not present an interpolated value as an observed source event.

Record:

- Interpolation interval.
- Boundary method.
- Source points used when available.
- Quality returned by OSI.

### 5.3 Summary values

Summary values include interval average, minimum, maximum, count, or another
approved aggregate.

The current trend export is treated as an interval summary.

For live queries, confirm:

- Summary type.
- Interval boundaries.
- Boundary inclusion.
- Calculation basis.
- Quality aggregation.
- Time-weighted or event-weighted behavior.

Do not assume that a PI summary matches the current exported `Avg Value`.

### 5.4 Digital states

Digital states are categorical values.

Preserve the source state text or identifier.

Map a digital state only through an approved mapping.

Do not convert an unknown state to zero or `false`.

Unit-status tags are not present in the current approved mapping.

They require confirmation.

## 6. Timestamp Semantics

The adapter must distinguish:

- Source observation time.
- Interval start and end.
- Historian availability time when available.
- WGDSS receive time.
- WGDSS ingestion time.
- Forecast issue time.

The adapter must:

1. Request an explicit time range.
2. Preserve source offsets.
3. Normalize to the approved WGDSS time convention.
4. retain the original source time.
5. Reject or flag malformed times.
6. identify future-dated records.
7. identify late or revised values.
8. expose a complete-data watermark.

Current file intake uses `America/Port_of_Spain`.

OSI timestamp behavior requires confirmation.

WGDSS must not use a value before its `available_at` time.

## 7. Data-Quality Flags

The adapter must preserve the complete OSI status returned by the interface.

The adapter must not infer source quality from the numeric value.

The approved quality policy must define:

- Accepted quality.
- Conditionally accepted quality.
- Rejected quality.
- Unknown quality.
- Substituted or interpolated quality.
- Shutdown or maintenance states.
- Calculation failure states.
- Stale values.

Current export strings include `Good`, `Questionable`, and `Other`.

Their production meanings require confirmation.

## 8. Authentication and Service Accounts

Use a dedicated service account.

The account must:

- Have read-only permission.
- Have access only to approved data.
- Have no configuration permission.
- Have no command permission.
- Have no alarm-acknowledgement permission.
- Follow T&TEC credential rotation policy.

The exact authentication method requires confirmation.

Store secrets in the approved runtime secret store.

Do not store secrets in:

- Git.
- `.env.example`.
- Browser code.
- URLs.
- logs.
- Screenshots.
- Import metadata.

## 9. Certificates and Firewall Rules

The production design must define:

- Connector source zone.
- Connector destination zone.
- Approved source and destination addresses.
- Approved port and protocol.
- Direction of connection.
- TLS requirement.
- Certificate issuer.
- Trust-store owner.
- Certificate renewal.
- Host allowlist.
- Deny-by-default rules.
- Emergency disable procedure.

Do not disable certificate verification.

Do not expose an OSI service to the public internet.

## 10. Batching, Pagination, and Query Limits

The adapter must use bounded requests.

For each request:

1. Set a start time.
2. Set an end time.
3. Set a page or record limit.
4. Record the query watermark.
5. Process each page idempotently.
6. Stop when the source reports completion.
7. Detect repeated pages or cursors.
8. Record partial failures.

The adapter should batch points only when the approved interface supports it.

The following values require confirmation:

- Maximum time span.
- Maximum points per request.
- Maximum values per response.
- Page size.
- Request rate.
- Concurrent request count.
- Timeout.
- Retry count.

Do not use an unbounded historical query in a live process.

## 11. Connection Health

The provider `health()` result should contain:

- Overall state.
- Read-only state.
- Connection state.
- Authentication state.
- Certificate state.
- Source watermark.
- Watermark age.
- Last successful request time.
- Last error category.
- Mapping version.
- Required-tag coverage.

Do not include secret values.

The current placeholder returns `DISABLED`.

## 12. Failure Recovery

### 12.1 Connection failure

1. Stop new query work after the circuit opens.
2. Keep the last accepted watermark.
3. Show `DATA UNAVAILABLE`.
4. Record the failure without credentials.
5. Retry only under the approved policy.
6. Resume from the last complete watermark.
7. reconcile the recovered range.

### 12.2 Partial response

1. Do not advance the complete watermark.
2. Store the page only when idempotent staging is available.
3. Mark the batch incomplete.
4. Retry the failed range.
5. Check for duplicate records.

### 12.3 Late or revised values

1. Preserve the earlier raw record.
2. Store revision evidence.
3. Rebuild affected derived snapshots.
4. Do not change an already issued forecast.
5. Record the difference in the audit log.

### 12.4 Quality or unit conflict

1. Quarantine the affected field.
2. Mark dependent output unavailable or degraded.
3. Do not apply an inferred conversion.
4. Notify the data owner.
5. Resume after mapping approval.

### 12.5 Offline source

An approved file export can provide a separate batch path.

Label the batch path clearly.

Do not label it live.

Do not substitute mock data.

## 13. Monitoring and Audit Records

Monitor:

- Adapter process state.
- Authentication failures.
- Certificate expiry.
- Query latency.
- Query error rate.
- Rate-limit responses.
- Pagination progress.
- Source watermark.
- Per-field age.
- Missing approved points.
- Quality distribution.
- Unit conflicts.
- Late and revised records.
- Staging backlog.
- Forecast availability.

Audit records should include:

- Adapter version.
- Connector instance.
- Mapping version.
- Approved point set version.
- Request identifier.
- Requested time range.
- Response record count.
- Duplicate count.
- Rejected count.
- Watermark before and after.
- Result state.
- Error category.

Audit retention requires confirmation.

## 14. WGDSS-to-OSI Mapping

No production mapping is approved.

The following table records current export evidence and required decisions.

| WGDSS field | OSI tag or AF attribute | Unit | Data type | Frequency | Required quality | Transformation | Owner | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `current_demand_mw` | `PTL132 GENERATION TOTALS` in current export | Requires confirmation | Numeric interval summary | Irregular export intervals | Requires confirmation | Duration-weighted hourly alignment; semantic mapping requires approval | `<T&TEC_DATA_OWNER>` | Requires confirmation |
| `temperature_c` | `MHO132 AVERAGE AMBIENT TEMPERATURE` in current export | Requires confirmation | Numeric interval summary | Irregular export intervals | Requires confirmation | Duration-weighted hourly alignment | `<T&TEC_DATA_OWNER>` | Requires confirmation |
| `spinning_reserve_mw` | `GSYS SYSTEM_CORRECTED_SPIN_TOTAL` in current export | Requires confirmation | Numeric interval summary | Irregular export intervals | Requires confirmation | Preserve as separate Corrected System Spin context | `<T&TEC_DATA_OWNER>` | Requires confirmation |
| `available_capacity_mw` | `GSYS SYSTEM_AVAIL_TOTAL` in current export | Requires confirmation | Numeric interval summary | Irregular export intervals | Requires confirmation | Duration-weighted hourly alignment; TA meaning requires approval | `<T&TEC_DATA_OWNER>` | Requires confirmation |
| `online_capacity_mw` | `GSYS SYSTEM_ONLN_TOTAL` in current export | Requires confirmation | Numeric interval summary | Irregular export intervals | Requires confirmation | Duration-weighted hourly alignment; TRA meaning requires approval | `<T&TEC_DATA_OWNER>` | Requires confirmation |
| Unit status | `<OSI_TAG_OR_AF_ATTRIBUTE>` | `<UNIT_OR_STATE_SET>` | Digital or numeric | `<FREQUENCY>` | `<REQUIRED_QUALITY>` | `<APPROVED_TRANSFORMATION>` | `<T&TEC_DATA_OWNER>` | Requires confirmation |

The current code also recognizes
`MHO132 TRINIDAD AVERAGE AMBIENT TEMP` as a historical temperature alias.

Do not treat that alias as an approved production point without confirmation.

## 15. Adapter Contract

A future OSI adapter should implement:

- `get_grid_status()`
- `get_generation_status()`
- `latest_values()`
- `range_values(start_at, end_at)`
- `health()`
- `watermark()`

It should return:

- Normalized values.
- Per-field source tags.
- Source timestamps.
- Availability timestamps.
- Raw quality.
- Normalized quality.
- Source units.
- Mapping version.
- Source watermark.

The adapter must not contain a write method.

## 16. Configuration Boundary

The repository defines these disabled placeholders:

- `HISTORIAN_READ_ONLY_ENABLED`
- `HISTORIAN_ENDPOINT`
- `HISTORIAN_AUTH_MODE`
- `HISTORIAN_CA_CERT_PATH`
- `HISTORIAN_TAG_MAP_JSON`
- `HISTORIAN_UNITS_JSON`
- `HISTORIAN_QUALITY_POLICY`
- `HISTORIAN_NETWORK_ZONE`
- `HISTORIAN_STALE_AFTER_SECONDS`

Blank defaults are intentional.

The stale default is a prototype value.

Production values require approval.

## 17. Acceptance Tests

A future OSI adapter must pass:

1. Read-only role verification.
2. Prohibited method and permission test.
3. Authentication success and failure tests.
4. Certificate trust and expiry tests.
5. Firewall allow and deny tests.
6. Recorded-value query test.
7. Interpolated-value label test.
8. Summary-value semantics test.
9. Digital-state preservation test.
10. Raw quality preservation test.
11. Approved quality-map test.
12. Timestamp and offset test.
13. Pagination and batch test.
14. Query-limit test.
15. Partial-response recovery test.
16. Duplicate and replay test.
17. Late and revised value test.
18. Unit mismatch test.
19. Stale-watermark test.
20. No-future-data forecast test.
21. Source-to-WGDSS reconciliation test.
22. Health and monitoring test.

Run the tests against an approved non-production OSI environment.

## 18. Enablement Gate

Do not enable `HistorianGridProvider` until:

1. OT approves the architecture.
2. OSI engineering confirms the product and version.
3. OSI engineering approves the interface.
4. Control Engineering approves tag semantics and units.
5. Cybersecurity approves identity, certificates, and firewall rules.
6. Data owners approve retention and use.
7. The mapping table is complete.
8. A non-production integration test passes.
9. Read-only security tests pass.
10. Reconciliation with an approved display passes.
11. Monitoring and rollback procedures pass.
12. Operator acceptance testing passes.

See [SCADAIntegrationGuide.md](SCADAIntegrationGuide.md) for the shared
staging, quality, alignment, and rollback requirements.
