# Code Review Findings and Fixes

## 1. Scope

This register records an independent source-code review of the WGDSS
repository and the changes applied as a result.

Review date:

```text
2026-07-29
```

Reviewed branch:

```text
experiment/live-scada-snapshot
```

The review read backend application code, providers, services, models,
configuration, and the frontend dashboard. It did not read generated
directories, virtual environments, or vendor bundles.

Findings were accepted only when the reviewer could cite the responsible code
and describe an input or state that produces the wrong behaviour. Findings that
existing guards already prevented were discarded.

This register does not replace [KnownRisksAndOpenDecisions.md](KnownRisksAndOpenDecisions.md).
That document records unresolved decisions requiring an owner. This document
records defects and their disposition.

## 2. Disposition Summary

| Disposition | Count |
| --- | --- |
| Fixed and verified | 19 |
| Referred to the risk register | 3 |
| Severity corrected after direct verification | 1 |

Three findings were deliberately not code-fixed. They require a design decision
rather than a patch and are recorded as `KR-009`, `ML-020`, and `SD-031`.

`CR-021` and `CR-022` were found by a second independent review pass after the
first set of fixes had been applied. `CR-021` is a high-severity leakage defect
of the same class as `CR-001`, in a code path the first pass did not read.

`CR-018` is counted as fixed. Its finding was real and is resolved, but by a
different route than first attempted: the setting was removed rather than
activated. The first approach was withdrawn after independent review showed it
would have bypassed the `CR-003` error handler. See section 7.2. No finding in
this register was dismissed as invalid; one had its severity corrected, in
section 8.

## 3. Fixed Findings

| ID | Severity | Area | Finding |
| --- | --- | --- | --- |
| CR-001 | High | Forecast features | Feature-side lags, rolling windows, and rates were not gated on source availability |
| CR-002 | High | Frontend | `time_context` was dereferenced without a guard and could blank the dashboard |
| CR-003 | High | API | Error responses were emitted without correlation or security headers |
| CR-004 | High | SCADA archive | The archive member size guard trusted attacker-controlled metadata |
| CR-006 | Medium | Configuration | A wildcard CORS origin silently produced an empty allowlist |
| CR-007 | Medium | API | A blocking database call ran directly on the event loop |
| CR-008 | Medium | API | Routes returned generic errors for documented upstream failures |
| CR-009 | Medium | API | Two `DashboardService` instances defeated the last-known-good cache |
| CR-010 | Medium | Capacity planning | Headroom validation was skipped on inconsistent telemetry |
| CR-011 | Medium | Frontend | A stale snapshot response could overwrite a newer one |
| CR-012 | Medium | Frontend | The polling interval was rebuilt on every tick |
| CR-013 | Medium | SCADA alignment | A sparse holdout raised `StatisticsError` instead of degrading |
| CR-015 | Low | Frozen model | A v1-only `predict()` path was dead and unsafe against v2 artifacts |
| CR-016 | Low | Frontend | `DashboardTimeContext` had no consumers |
| CR-017 | Low | Database | `get_db()` was never used as a dependency |
| CR-018 | Low | Configuration | `DEBUG` was parsed but never applied |
| CR-020 | Low | API tests | Header behaviour was asserted only against the handler, not the middleware stack |
| CR-021 | High | Live SCADA experiment | Experiment features admitted intervals by observation timestamp without checking availability |
| CR-022 | Low | Documentation | Canonical documents described removed settings, a removed component, and a machine-specific path |

### 3.1 CR-001 Feature Availability Gating

File:

```text
backend/app/services/forecast_dataset_service.py
```

The target-side helpers `_target_lag_demand` and `_target_same_hour_average`
rejected any snapshot whose `available_at` fell after the row's feature
timestamp. The feature-side helpers `_lag_demand`, `_lag_value`,
`_rolling_average`, `_rolling_value`, `_rolling_stddev`, `_same_hour_average`,
and `_rate` did not. They resolved snapshots by observation hour alone.

A snapshot's `available_at` is the latest contributing source interval end. A
single delayed or backfilled field can therefore place one hour bucket's
availability after a later hour's issue time. The ungated helpers still read
that bucket, so values that were not known at issue time entered the feature
vector.

This affected training rows and live inference rows. It also reached model
selection, because `same_hour_yesterday_forecast` and
`seasonal_naive_weekly_forecast` in `demand_forecast_baselines.py` fall back to
the ungated `lag_24h_demand_mw` and `lag_168h_demand_mw` fields.

The fix gates the lookup map rather than each of the roughly fifty call sites.

In `_build_rows`, snapshots are admitted into a gated map in availability order
as the issue clock advances. The ungated map is retained only for the target
lookup, which is validated separately and deliberately requires a target that
was not yet available at feature time.

Bucket keys are hour-floored. `ScadaGridSnapshot.timestamp` is unique, but that
uniqueness does not by itself guarantee one snapshot per observation hour,
because two distinct timestamps may fall inside the same hour. Admission order
is availability, so the per-bucket winner is selected by greatest observation
timestamp rather than by admission order. That reproduces the last-wins result
of `_snapshots_by_observation_hour`, whose input is ordered by timestamp, and
prevents the gated map from diverging from a filter-then-rebuild.

In `_inference_rows_from_collections`, the lookup map is now built from the
already-computed availability-filtered list rather than the full set.

Regression tests:

```text
backend/tests/test_forecast_dataset_service.py
  test_feature_lags_exclude_snapshots_not_yet_available_at_issue_time
  test_inference_lags_exclude_snapshots_not_yet_available_at_cutoff
```

Both tests were confirmed to fail before the fix. Each reported a leaked value
of `850.0 MW` where `None` was required.

This change alters model input values. See section 5.

### 3.2 CR-002 Dashboard Time Context Guard

File:

```text
frontend/src/pages/Dashboard.tsx
```

Every other snapshot section was coalesced to a fallback before use. The
`time_context` section was dereferenced directly at approximately fifteen
sites. One site already wrote `snapshot.time_context ?? null`, confirming the
value can be absent.

No error boundary existed. A missing `time_context` therefore unmounted the
React tree and left an empty page.

The fix introduces a guarded `timeContext` local with an inert active-day
default and routes all dereferences through it. The single site that handles
`null` explicitly is unchanged.

A new `ErrorBoundary` component wraps the dashboard in
`frontend/src/main.tsx`. It states that displayed values are not current and
must not be used for operational decisions until a successful reload.

### 3.3 CR-003 Error Response Headers

File:

```text
backend/app/main.py
```

`request_logging_middleware` re-raised before applying `X-Request-ID`,
`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, and
`Cache-Control`. Unhandled exceptions produced responses carrying none of them.

Header application moved into `_apply_response_headers`. A new
`unhandled_exception_handler` returns a headed `500` response with a generic
detail and the correlation identifier. Starlette re-raises after the handler
runs, so server-side logging and test propagation are unchanged.

The handler does not return exception text to the client.

Regression tests:

```text
backend/tests/test_response_headers.py
```

Four tests call the handler directly. Two further tests drive the assembled
application through its ASGI callable, which proves handler registration and
request-state propagation across the middleware stack. `TestClient` was not
used because it requires an HTTP test dependency this project does not install.

Known limitation: an unhandled cross-origin error still does not acquire CORS
headers, because `CORSMiddleware` sits inside the outer server-error
middleware. A browser client therefore cannot read the improved JSON error
body. This is pre-existing behaviour and was not changed.

### 3.4 CR-004 Archive Member Decompression Bound

File:

```text
backend/app/services/scada_archive_service.py
```

The guard compared `ZipInfo.file_size` against `MAX_ARCHIVE_MEMBER_BYTES` and
then called `ZipFile.read`. `file_size` is central-directory metadata and need
not match what the compressed stream inflates to. `read` materialises the whole
member before validating it.

A crafted archive with an understated `file_size` bypassed the limit.

`_read_member_bounded` now reads through `ZipFile.open` in one-megabyte chunks
and raises once real decompressed bytes exceed the limit.

### 3.5 CR-021 Live SCADA Experiment Feature Availability

File:

```text
backend/app/services/live_scada_feature_service.py
```

This defect was found by the independent review described in section 7, after
`CR-001` had been applied. It is the same class of leakage in a path the first
pass did not cover.

`LiveScadaFeatureService.build` admitted hourly points using
`point.timestamp <= inference_boundary` only. It never checked `available_at`,
although `SnapshotHourlyPoint.available_at` is a required field. Every admitted
point then fed the lag, rolling, rate, and same-hour helpers used to build the
frozen-model feature rows for the isolated experiment.

An interval whose observation timestamp falls at or before the boundary but
whose `available_at` falls after it therefore entered the feature vector before
it had finalized. This affected both `LATEST_AS_LIVE` and `HOLDOUT_REPLAY`
evaluation modes.

The cutoff is the issue point's own `available_at`, not the boundary timestamp.
`_inference_boundary` selects the boundary from observation timestamps, so
comparing `available_at` against the boundary would have excluded the issue
point itself and left no usable feature row. Every interval that had finalized
by the moment the boundary observation became available is admitted; the rest
are withheld and counted in a build warning.

Regression tests:

```text
backend/tests/test_live_scada_feature_service.py
  test_late_finalizing_interval_is_excluded_from_features
  test_all_intervals_are_used_when_each_finalized_in_time
  test_boundary_point_is_never_excluded_by_its_own_availability
```

The first test was confirmed to fail before the fix, reporting a leaked value
of `850.0 MW` where `None` was required. The third test exists specifically to
prevent a future change from reintroducing the boundary-exclusion error
described above.

The experiment writes to no production table and remains isolated. Its results
were nonetheless not leakage-safe before this change and must not be compared
against results produced before it.

### 3.6 CR-022 Documentation Corrections

Canonical documents described a configuration setting and a component that no
longer exist, and prescribed a machine-specific path.

| File | Correction |
| --- | --- |
| `docs/ConfigurationReference.md` | Removed the `DEBUG` row. Corrected the `CORS_ALLOWED_ORIGINS` failure behaviour, which still stated that `*` entries are removed. |
| `docs/FrontendGuide.md` | Recorded the removal of the unused time-context provider and distinguished it from the same-named API response type. Recorded `ErrorBoundary`. |
| `docs/TechnicalComponentInventory.md` | Replaced the removed provider entry with `ErrorBoundary`. |
| `docs/SystemArchitecture.md` | Replaced the provider reference with the actual local-state and `time_context` description. |
| `docs/README.md` | Added a dated 2026-07-29 validation entry. The 2026-07-27 entry is retained as an audit record. |
| `docs/TestingAndValidation.md` | Updated the current-facing test evidence to 227 backend tests and noted the prior figure. |
| `RUNBOOK.md` | Replaced an absolute developer-machine path with a repository-relative one. |

A second pass over the documentation found further stale statements, corrected
in the same finding:

| File | Correction |
| --- | --- |
| `docs/FrontendGuide.md` | Removed a instruction to treat the deleted provider file as dormant, which contradicted the correction earlier in the same document. |
| `docs/SystemArchitecture.md` | Updated the component diagram, which still drew the removed provider as a node. |

Five legacy documents describe removed items and are designated reference
material rather than canonical. None was visibly marked obsolete at the point
of use, so each now carries a supersession banner naming the removed item, the
current document, and this register:

```text
docs/PRESENT_TIME_NAVIGATION.md
docs/handover/ARCHITECTURE.md
docs/handover/CONFIGURATION_REFERENCE.md
docs/handover/INSTALL_CONFIG_DEPLOY.md
docs/handover/FILE_AND_COMPONENT_MAP.md
```

Their bodies are unchanged. They remain historical evidence.

### 3.7 Remaining Fixed Findings

| ID | Change |
| --- | --- |
| CR-006 | `Settings.cors_allow_all_origins` reports a configured wildcard. `main.py` honours it, disables credentialed requests, and logs a warning. A wildcard and credentials cannot be combined safely. |
| CR-007 | The health probe moved into `_probe_database` and runs through `asyncio.to_thread`, matching the pattern already used by `DashboardService`. |
| CR-008 | `dashboard.py`, `recommendations.py`, `generation.py`, and `weather.py` map `GridDataValidationError` to `502` and `RuntimeError` to `503`. |
| CR-009 | `app/api/shared_services.py` holds one `DashboardService`. Both routers import it, so a value cached by one route is visible to the other. |
| CR-010 | `_validate_startable_headroom` treats available capacity below TRA as zero headroom instead of returning without checking. |
| CR-011 | `loadSnapshot` sequences requests and discards responses superseded by a newer request. |
| CR-012 | The poll effect depends on a stable `isReplayMode` boolean rather than the `snapshot.replay` object, which was new on every fetch. |
| CR-013 | `_evaluate_series` returns an unscored result when no horizon could be scored. |
| CR-015 | `FrozenSnapshotModelService.predict()` was removed. It read a `pipeline` key that v2 artifacts do not contain and would have silently skipped every horizon. No production caller existed. Its v1-only test was removed and its fail-closed test now uses `predict_rows`. |
| CR-016 | `frontend/src/context/DashboardTimeContext.tsx` was deleted. It had no importers. |
| CR-017 | `get_db()` was removed from `app/database/session.py` and its package export. |
| CR-018 | The `DEBUG` setting, its validator, and its `.env.example` entry were removed. It was parsed but never applied. It was briefly wired to the FastAPI application during this work and then withdrawn. See section 7.2. |

## 4. Findings Referred to the Risk Register

### 4.1 KR-009 Timezone Semantics Under PostgreSQL

Hour bucketing and cutoff comparisons across `scada_snapshot_service.py`,
`scada_alignment_service.py`, `scada_batch_ingestion_service.py`, and
`batch_scada_grid_provider.py` read datetimes back from columns declared
`DateTime(timezone=True)` and treat the returned value as Trinidad wall-clock
time.

This holds under SQLite, which does not preserve `tzinfo` and returns the
stored field values unchanged. `app/database/engine.py` branches for
PostgreSQL, so PostgreSQL is a supported target. A PostgreSQL `timestamptz`
column returns the instant re-expressed in the session timezone. Nothing in
`engine.py` or `session.py` sets that timezone.

Hour-of-day semantics would therefore shift by the Trinidad UTC offset. The
current SQLite-only test suite cannot detect this.

This was not patched. Choosing between storing UTC with explicit conversion at
the boundaries, pinning the session timezone, or moving to naive local columns
is a design decision with migration consequences. It requires an owner.

### 4.2 ML-020 Weather Observation Availability Is Not Modelled

`CR-001` closed the SCADA feature path. It did not establish cutoff safety for
observed-weather feature values.

`forecast_dataset_service.py` selects `weather_by_hour[feature_timestamp]`
directly. The `Weather` model carries `created_at` but no observation
availability field, and `historical_weather_backfill_service.py` sets
`created_at` equal to the observation timestamp, which cannot demonstrate when
the observation actually became available.

This is pre-existing and was not introduced by these changes. It means the
broader cutoff-safe feature claim still rests on an undocumented assumption
about weather availability.

Closing it requires an availability field on weather observations and a
supplier statement about observation latency. Both need an owner.

### 4.3 SD-031 Raw Measurement Identity Includes Volatile Fields

`stable_record_hash` in `scada_data_contract.py` includes `min_time` and
`max_time`. A historian re-export that resolves those extremes differently
while reporting the same average and quality produces a different hash. The row
is then stored again.

Hourly aggregates are unaffected. `ScadaSnapshotService._deduplicate_measurements`
uses a narrower identity that excludes these fields. Only raw-row counts and
storage are affected.

This was not changed. Whether the extreme timestamps form part of a record's
identity is a source-semantics question for the SCADA data owner.

## 5. Model Consequence of CR-001

The frozen `demand-forecast-v5.0` artifact was trained on features produced by
the ungated code path.

The following are therefore unverified against the corrected feature
construction:

- The frozen artifact and its per-horizon estimators.
- All recorded holdout MAE, RMSE, and MAPE figures.
- Recorded prediction-interval coverage.
- Recorded baseline comparisons and per-horizon method selection.

No model was retrained during this work. Producing replacement metrics was
deliberately excluded, because a model release requires the engineering
approval path described in
[KnownRisksAndOpenDecisions.md](KnownRisksAndOpenDecisions.md) item `ML-016`.

Retraining and revalidation are recorded in [NEXT_TASKS.md](../NEXT_TASKS.md).

Until that work completes, published forecast accuracy figures must be treated
as provisional.

## 6. Verification

Backend:

```powershell
venv\Scripts\python.exe -m pytest -q
venv\Scripts\python.exe -m alembic check
```

Result: 227 tests passed. No new upgrade operations detected.

The suite contained 217 tests before this work. Eleven tests were added and one
v1-only test was removed.

| Added test file | Tests | Covers |
| --- | --- | --- |
| `tests/test_response_headers.py` | 6 | `CR-003`, `CR-020` |
| `tests/test_forecast_dataset_service.py` | 2 | `CR-001` |
| `tests/test_live_scada_feature_service.py` | 3 | `CR-021` |

Frontend:

```powershell
npm test
npm run build
```

Result: 13 tests passed. TypeScript compilation and the production build
succeeded.

Not performed:

- No model was retrained.
- No forecast accuracy figure was regenerated.
- No PostgreSQL integration run was executed.
- No browser, accessibility, or load testing was performed.
- No live SCADA or historian interface was contacted.

## 7. Independent Review and Corrections

The applied changes were then reviewed by a second agent reading the working
tree independently. That review produced two corrections to the work, one
additional referral, and one test-coverage improvement. They are recorded here
because a review record should show what it got wrong.

### 7.1 CR-001 Per-Bucket Selection

The first version of the fix, and the first version of this document, asserted
that a unique `ScadaGridSnapshot.timestamp` guarantees one snapshot per
observation hour.

That is false. Bucket keys are hour-floored, so the schema permits two distinct
timestamps inside one hour. Where that occurs, admitting in availability order
and admitting in observation order can select different rows.

The current producer appears to emit hourly bucket starts, so this was a latent
contract violation rather than observed corruption. The admission loop now
selects the greatest observation timestamp per bucket, which matches
filter-then-rebuild regardless of admission order. Section 3.1 was corrected.

### 7.2 CR-018 Withdrawn

`DEBUG` was initially wired to the FastAPI application so the documented
setting would take effect.

That was wrong. Starlette's `ServerErrorMiddleware` returns a traceback
response when `debug` is set and bypasses the registered exception handler
entirely. Enabling the setting would therefore have disclosed internal detail
to clients and silently reverted `CR-003` on every unhandled error.

The setting, its validator, and its `.env.example` entry were removed instead.
`LOG_LEVEL` remains the supported diagnostic control.

### 7.3 CR-020 End-To-End Header Coverage

The header tests originally called the exception handler directly and so could
not prove handler registration or request-state propagation. Two ASGI-level
tests were added that drive the assembled application.

### 7.4 Confirmed Without Change

The independent review confirmed that the gated map is used only for features,
that the retained ungated map reaches only the target lookup, that the
redundant gating in the target helpers is harmless, and that the CORS change
does not affect the existing development setup, which uses the Vite proxy and
does not rely on credentialed cross-origin requests.

## 8. Severity Correction

One finding was downgraded after direct verification.

The civil-hour join in `findHourlyDemandForecast` was initially reported as a
timezone defect affecting viewers outside Trinidad. Direct reading showed both
sides of the comparison resolve through the same viewer offset, so the match is
offset-invariant and correct for a fixed offset.

The residual exposure is limited to a viewer in a zone observing daylight
saving whose compared timestamps straddle a transition. Both sides are now
resolved in Trinidad civil time, which also matches every other formatter in
the file. This is recorded as hardening, not a defect fix.

It is retained here because a review record should show corrections as well as
confirmations.
