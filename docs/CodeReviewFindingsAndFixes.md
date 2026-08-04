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
| Fixed and verified | 34 |
| Referred to the risk register | 4 |
| Severity corrected after direct verification | 1 |

Nineteen findings came from reading the source, `CR-001` through `CR-022`.
Eleven came from a later review of the running application, `CR-023` through
`CR-033`, and are recorded in section 9. Two, `CR-034` and `CR-035`, were
reported by the repository owner from the running dashboard and are recorded in
section 10. Two more, `CR-038` and `CR-039`, were found while validating the
`v1.0-handover-rc1` release candidate and are recorded in section 12, together
with one unbounded-query defect that was deliberately referred rather than
fixed inside the release freeze.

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

## 9. Interface Review

A separate review examined the running application rather than the source. The
dashboard was driven at 1280x768 and 1366x768 across all eight workspaces in
both themes, and measurements were taken from live computed styles.

Findings were confirmed against the running application before and after each
change. This section records defects found that way.

| ID | Severity | Area | Finding |
| --- | --- | --- | --- |
| CR-023 | High | Provenance | The advisory banner was truncated, hiding the valid data window |
| CR-024 | High | Theme | The light theme was partially applied, leaving controls unreadable |
| CR-025 | High | Legibility | 101 elements rendered at 10px or below, 42 of them at 8px |
| CR-026 | High | Contrast | `text-slate-500` failed AA at every size in use |
| CR-027 | High | Keyboard | No control carried a visible focus indicator |
| CR-028 | High | Load | The replay poll issued overlapping requests until the backend saturated |
| CR-029 | Medium | Clarity | `TRA Freshness` presented a quality code as a staleness value |
| CR-030 | Medium | Assistive tech | The workspace tabs had no tab semantics or arrow-key navigation |
| CR-031 | Medium | Assistive tech | No value change was announced, including capacity status |
| CR-032 | Medium | Clarity | The replay index showed a different year beside the operational time |
| CR-033 | Low | Legibility | Forecast timestamps truncated the `AST` zone marker |

### 9.1 CR-023 Provenance Banner Truncation

`.mode-evidence em` was `white-space: nowrap` inside a width-capped flex item.
At 1366x768 the notice needed 557px and had 296px, losing 58 of 121 characters.

The operator saw the source description and never saw the sentence naming the
usable five-tag window. That window is the evidence boundary the rest of this
system is built to communicate. The notice now wraps and is never elided.

### 9.2 CR-024 Light Theme

`.mode-bar`, `.dashboard-workspace`, and the day-navigation controls set dark
backgrounds in raw CSS rather than through `bg-slate-*` utilities, so the
class-based light overrides never matched them. Those surfaces stayed dark
while surrounding panels turned light.

Pale accent tints intended for dark panels were also retained. The active tab
label rendered at 1.07:1 against its background, which is not legible. Twenty
three elements fell between 1.06:1 and 1.19:1.

Each accent family is now remapped to a dark tint of the same hue so status
colour still carries meaning, and the three raw-CSS surfaces have light
equivalents. Measured after the change: zero failures in either theme.

### 9.3 CR-028 Overlapping Snapshot Requests

This was found by running the application rather than by reading it.

The snapshot endpoint performs frozen-model inference and was measured at
approximately 9.5 seconds. The replay poll interval is 5 seconds. Each poll
therefore issued a request before the previous one returned, and the overlap
compounded until the worker stopped responding. Both `/health` and
`/api/v1/dashboard/snapshot` timed out, and the worker had to be restarted.

Request sequencing prevents a stale response from overwriting a newer one, but
it does not prevent the request being issued. The poll now skips a tick while a
request is still in flight. Operator-initiated loads are never skipped.

The underlying endpoint latency is unchanged and remains an open performance
question. See `TST-004`.

### 9.4 Remaining Interface Findings

| ID | Change |
| --- | --- |
| CR-025 | All arbitrary text sizes below 11px were raised to an 11px floor, and the two raw-CSS rules at `0.55rem` and `0.62rem` were raised to `0.7rem`. Measured after the change: no text below 11px, and no new overflow on any workspace at either resolution. |
| CR-026 | The 27 `text-slate-500` usages were moved to `text-slate-400`, which clears AA at the sizes in use. |
| CR-027 | A `:focus-visible` outline is applied to every interactive element, with a darker variant for the light theme. Verified with real keyboard input rather than programmatic focus. |
| CR-029 | Split into `TRA Quality` and `TRA Age`. Source quality and source age are independent facts, and presenting them as one value read as though newly arrived data were untrustworthy. |
| CR-030 | The tab strip is a real `tablist` with `role="tab"`, `aria-selected`, roving `tabindex`, and left/right arrow navigation. The existing tests were updated from `getByRole("button")` to `getByRole("tab")`, since they asserted the previous semantics. |
| CR-031 | Capacity status and replay playback state are announced through live regions. |
| CR-032 | The replay index is labelled `Archive index (not operational time)`. It is a sequencing position whose date can differ from the operational date, and it previously sat unqualified beside a real timestamp showing a different year. |
| CR-033 | The six-hour outlook rows are consecutive hours, so the redundant calendar date was removed and the `AST` zone marker is retained. The ellipsis had been removing the zone rather than the date. |

### 9.5 Interface Verification

Measured on the running application across all eight workspaces, in both
themes, at 1280x768 and 1366x768:

- Contrast failures: 0 in both themes. Previously 48 dark and 23 light.
- Smallest rendered text: 11px. Previously 8px.
- Elements overflowing the viewport: 0.
- Truncated text: none.
- Document scroll: none in either axis.
- Focus indicator: present, confirmed with real keyboard input.
- Tab semantics: one `tablist`, eight `tab` elements, arrow navigation working.

Frontend suite: 13 tests pass. TypeScript compilation and production build
pass. Backend suite unchanged at 227 tests.

Not covered: no visual inspection was performed. The browser pane was not
displayed during this review, so all findings come from computed-style and
layout measurement. Visual hierarchy, chart legibility, and spacing rhythm
were not assessed. Accessibility findings here are not a substitute for the
audit recorded as `TST-006`.

## 10. Reported Interface Defects

Two defects were reported by the repository owner from the running dashboard
and confirmed by measurement.

| ID | Severity | Area | Finding |
| --- | --- | --- | --- |
| CR-034 | Medium | Grid Operations | The two panels were unequal widths and their lists began on different baselines |
| CR-035 | Medium | Risk | The gauge caption wrapped inside the ring and collided with the stroke |

### 10.1 CR-034 Grid Operations Alignment

The workspace used `xl:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)]`, producing
tracks of `435.792px` and `532.646px`. The two panels were therefore unequal
and sat on fractional pixel boundaries.

The vertical mismatch had a separate cause. `Unit Readiness` contained a
three-column summary strip above its list, while `Station Dispatch` began its
list immediately. Measured at 1494px wide, the left list started at `452` and
the right at `517`, a 65px offset across the gap.

Those three values, TRA-Demand Gap, Corrected System Spin, and Spin Adjustment,
are system-level rather than unit-level. They were hoisted above both panels,
which removes the offset and places them next to the other system totals. The
columns are now equal.

Equalising the columns narrowed `Unit Readiness` and began truncating unit
identifiers, so the unit row now gives the identifier more of the row and its
metric group less. `StationDatum` labels lost their wide tracking, which had
pushed `Headroom` past its column.

Measured at 1366x768 after the change: panel widths equal at 484px, list widths
equal at 463px, both lists starting at `y=516`. Width delta 0, baseline delta 0,
no truncation, no overflow.

### 10.2 CR-035 Risk Gauge Readability

The ring rendered at 82px with a 13-unit stroke, giving a usable inner diameter
of 66.9px. The overlay held both the percentage and a `Maximum need` caption at
11px with `0.12em` tracking, occupying 66px by 55px.

A circle's usable width away from the centre is the chord, not the diameter, so
the caption wrapped onto two lines and the second line met the stroke.

The caption now sits below the ring, leaving only the value inside. The ring is
larger and its stroke is proportionally thinner.

Measured after the change: ring 96px at 1366x768, inner clear diameter 80.6px,
value at 20px occupying 44px, caption on one line outside the ring.

### 10.3 Verification

Measured on the running application at 1366x768 and 1494x934:

- Grid Operations: panel width delta 0, list baseline delta 0, no truncation.
- Risk: caption on one line outside the ring, value fits the inner diameter.
- No element overflows the viewport on either workspace.
- No document scroll in either axis.

Frontend suite: 13 tests pass. TypeScript compilation and production build pass.

Not covered: the browser pane renders at a reduced scale in this environment, so
these were confirmed by measurement and by a low-resolution capture rather than
by close visual inspection.

## 11. Retraining and Structural Hardening

Three follow-up items were carried out in order: retrain against the corrected
features, make the availability gate structural, and settle the timezone
contract.

| ID | Severity | Area | Finding |
| --- | --- | --- | --- |
| CR-036 | Medium | Forecast features | The availability gate was a convention each helper had to remember |
| CR-037 | High | Time handling | Two hour-bucketing helpers truncated without converting timezone |
| ML-021 | High | Model governance | The release gate compares against one selected baseline, not the strongest |

### 11.1 Retraining Against Corrected Features

The dataset was rebuilt after `CR-001` and `CR-021`: 23,217 direct-horizon rows
from 5,832 hourly snapshots, 63 skipped.

Holdout results per horizon:

| Horizon | Selected method | MAE MW | Status |
| --- | --- | --- | --- |
| 1h | Ridge + SimilarPeriods | 18.52 | ML_ACTIVE |
| 2h | LoadStateResidual HistGradientBoosting + SimilarPeriods | 21.43 | ML_ACTIVE |
| 3h | similar_periods | 34.51 | BASELINE_ACTIVE |
| 4h | LoadStateResidual HistGradientBoosting + SimilarPeriods | 25.85 | ML_ACTIVE |
| 5h | ExtraTrees + SimilarPeriods | 28.08 | ML_ACTIVE |
| 6h | ExtraTrees + SimilarPeriods | 28.52 | ML_ACTIVE |

**No frozen artifact was produced.** `FrozenModelArtifactService.export` requires
a validated ML candidate at every horizon and raised
`Validated ML artifact missing horizons: [3]`. The gate behaved correctly and
the existing artifact on disk was left untouched, verified by hash.

**Follow-up on 2026-08-03:** This statement records the first export attempt.
It is not the current artifact state. The release gate was changed to compare
against the strongest chronological-holdout baseline, and schema v3 was added
to serialize a reproducible baseline-active horizon. A later supervised run
exported the current schema-v3 artifact. It uses fitted models at +1h and +2h
and `seasonal_naive_weekly` at +3h through +6h. The reviewed artifact and hash
are recorded in [MODEL_ARTIFACT_STATUS.md](MODEL_ARTIFACT_STATUS.md).

The previously recorded figures of 22.50, 23.32, 25.18, 26.48, 27.48, and
26.50 MW were measured on leaky features and are not comparable.

### 11.2 ML-021 The Release Gate Uses the Wrong Baseline

This is the most consequential result of the retrain and it is unresolved.

`_select_best_baseline` chooses the lowest-MAE baseline on the walk-forward
validation folds, and that choice becomes the comparison the ML gate must beat.
It selected `similar_periods` at every horizon. On the untouched chronological
holdout, `seasonal_naive_weekly` is materially better:

| Horizon | Released model MAE | seasonal_naive_weekly MAE | Gate compared against |
| --- | --- | --- | --- |
| 1h | 18.52 | 25.72 | similar_periods 31.04 |
| 2h | 21.43 | 25.88 | similar_periods 32.45 |
| 3h | 34.51 | **26.14** | similar_periods 34.51 |
| 4h | 25.85 | 25.88 | similar_periods 36.94 |
| 5h | 28.08 | **26.19** | similar_periods 37.08 |
| 6h | 28.52 | **25.64** | similar_periods 37.41 |

At 3h, 5h, and 6h a trivial same-hour-last-week predictor beats the selected
model, while the release status still reads `ML_ACTIVE, beats baseline` because
the comparison is made against a weaker baseline. At 4h the two are level.

`NEXT_TASKS.md` states that a model must beat chronological baselines before
activation. That rule is currently satisfied against one baseline rather than
the best available one, so it does not deliver what it promises.

At the time of this finding, no code was changed. The later follow-up selects
the strongest baseline on the chronological holdout and records that selection
in `candidate_metrics.baseline_selection`. This fixes the false `ML_ACTIVE`
claim for the current prototype, but it does not create formal operational
approval. `ML-003` and `ML-016` still need T&TEC owners and acceptance limits.

### 11.3 CR-036 Structural Availability Gate

Feature helpers previously received a plain hour-keyed `dict` and were expected
to check `available_at` themselves. Two defects of that exact shape were found,
the second in code written after the first was fixed, so the convention is not
sufficient.

`app/services/as_of_lookup.py` introduces `AsOfLookup`. It owns the cutoff,
admits an entry only once its availability has passed, and exposes `value_at`
rather than `get` so a raw dict cannot be substituted silently. It refuses a
read before a cutoff is set and refuses a cutoff that moves backwards. A
rolling mode admits entries in availability order as the issue clock advances,
keeping the training build at O(n log n).

All three feature-row construction sites now use it:

```text
forecast_dataset_service._build_rows                  rolling cutoff
forecast_dataset_service._inference_rows_from_collections   fixed cutoff
live_scada_feature_service.build                      fixed cutoff
```

The ungated observation map is retained in `_build_rows` under the distinct
name `target_by_hour`, used only for the target lookup, which deliberately
requires a target that was *not* available at feature time.

Tests are in `backend/tests/test_as_of_lookup.py`, including a check that the
rolling admission cannot diverge from a filter-then-rebuild.

This refactor is behaviour-preserving. The rebuilt dataset produced an
identical row count and an identical feature fingerprint
(`43d7c33ce117355d35f2f86a37dd5362c000131b0f82499946c06d29ab629cb8`) before and
after, so the retrained results in section 11.1 remain valid.

### 11.4 CR-037 Timezone Contract

`KR-009` is resolved.

An initial pass fixed only the two helpers found by inspecting bucketing
function definitions. Independent review then showed that scan was too narrow:
several other services read datetimes from the database and stripped or
truncated them without converting. The claim that "only two helpers were
unsafe" was wrong and is corrected here.

The two originally found:

| Helper | Before | Behaviour |
| --- | --- | --- |
| `forecast_dataset_service._hour_key` | converted via `_local_naive` | safe |
| `batch_scada_grid_provider._local_naive` | converted | safe |
| `scada_snapshot_service._hour_bucket` | `replace(minute=0, ...)` | kept the UTC hour |
| `scada_alignment_service._hour_key` / `_ceil_hour` | `replace(tzinfo=None)` | discarded the offset |

`replace(tzinfo=None)` is not a conversion. It keeps the wall-clock fields and
drops the offset, which is exactly the four-hour shift the register warned
about.

`app/services/trinidad_time.py` now states the contract: any datetime read from
the database is normalised to naive Trinidad local time before it is truncated,
bucketed, or compared. `hour_floor` and `hour_ceil` convert and then truncate,
so a caller cannot truncate an unconverted value. Trinidad observes UTC-04:00
year round with no daylight saving, so naive local is unambiguous.

`ScadaSnapshotService` also normalises both interval bounds once at the point
they enter the overlap computation. Without that, the normalised bucket key
would be compared against an unnormalised interval end and raise.

A second sweep searched for the *patterns* rather than the function names, and
normalised every remaining site that reads a database datetime:

```text
demo_replay_service            11 sites, including _ceil_hour
model_status_service            3 sites
present_day_service             2 sites
scada_replay_forecast_service   1 site
demo_load_forecast_service      1 site (_hour_key)
frozen_snapshot_model_service   1 site (_naive)
```

`replace(tzinfo=None)` is retained deliberately in two places. In
`live_scada_feature_service` the values are already Trinidad-aware from the file
provider, and `demo_replay_service._utc_now_naive` is an internal elapsed-time
clock only ever compared against values it set itself.

No schema migration was required. The columns remain `DateTime(timezone=True)`.

Tests in `backend/tests/test_trinidad_time.py` feed aware UTC values, which is
what a PostgreSQL read looks like, so the regression is caught without needing
PostgreSQL. A PostgreSQL integration run is still outstanding under `TST-009`.

### 11.5 Verification

```powershell
venv\Scripts\python.exe -m pytest -q
venv\Scripts\python.exe -m alembic check
```

Result: 240 tests pass, no new upgrade operations. The suite was 227 before
this work; 13 tests were added across `test_as_of_lookup.py` and
`test_trinidad_time.py`.

At this review checkpoint, no frozen artifact was exported, no PostgreSQL run
was executed, and the `ML-021` baseline question was not decided. The later
artifact follow-up is recorded in [MODEL_ARTIFACT_STATUS.md](MODEL_ARTIFACT_STATUS.md).
The PostgreSQL integration run remains outstanding.

## 12. Release-Candidate Validation Findings

These two defects were found on 2026-08-03 while validating the
`v1.0-handover-rc1` candidate. Both were fixed in that candidate. Full context
is in [ReleaseRecord-v1.0-handover-rc1.md](ReleaseRecord-v1.0-handover-rc1.md)
section 5.

### 12.1 CR-038 Mixed Source Regime Broke the Replay Window Opening

Severity: high. Reproducible on the validation date.

File:

```text
backend/app/services/demo_replay_service.py
```

`GET /api/v1/dashboard/snapshot` returned HTTP 500 with
`ValueError: At least 48 chronological observations are required`.

`_full_day_forecast` chose between three training histories. When the SCADA
regime was active but fewer than `MIN_REQUIRED_HISTORY_ROWS` finalized SCADA
hours existed, it took a middle branch that read demo observations from
`replay_start` and overlaid SCADA where present. Two problems followed.

First, that window is bounded below by `replay_start`, so inside the first 48
hours of the replay window it collected too few rows and the forecast service
raised an unhandled error.

Second, the branch silently mixed SCADA rows with synthetic fallback values.
That contradicts the documented source-regime rule and contradicts the intent
already asserted by
`test_full_day_forecast_never_mixes_scada_and_simulation_training`, which named
the invariant but did not cover this branch.

Reachability is not theoretical. `_mapped_wallclock_cursor` maps the wall-clock
day-of-month onto the replay month, so on any day-of-month 3 or 4 the
clock-aligned cursor lands inside that span. `Reset` lands there too. The
validation run on 2026-08-03 hit it on the first request.

Fix: a day counts as SCADA-backed for training only when at least
`MIN_REQUIRED_HISTORY_ROWS` finalized SCADA hours exist. Otherwise it is a day
outside complete SCADA coverage and trains on the synthetic archive under the
`simulation` label, which is the documented behaviour. The mixed branch was
removed, and `source_signature` and `allow_ml_fit` now follow the training
regime rather than the display regime. Display overlay behaviour is unchanged.

Regression test:

```text
backend/tests/test_demo_replay_service.py
  test_full_day_forecast_opens_replay_window_without_mixed_history
```

Referred for owner decision: during the degraded opening window the chart's
revealed day rows still come from the SCADA overlay while the full-day profile
trains on the synthetic archive. The profile is labelled `simulation`, so the
mismatch is disclosed rather than hidden, but the receiving team should decide
whether the opening window should instead suppress the full-day profile.

### 12.2 CR-039 Station Dispatch Clipped at the Control-Room Width

Severity: medium. Introduced by commit `6ac4929` in the same candidate and
caught by the 1366 x 768 browser check.

File:

```text
frontend/src/pages/Dashboard.tsx
```

The density pass moved `h-full` on the Station Dispatch list behind the `2xl:`
breakpoint. Below 1536 px the scroll container was sized by its content instead
of its parent, so at the 1366 x 768 control-room target the list grew past the
workspace and the last stations were clipped by the workspace
`overflow-hidden` instead of scrolling.

Measured at 1366 x 768 — before: workspace overflow 203 px, list `clientHeight`
418 px against a 224 px parent. After: workspace overflow 20 px, list
`clientHeight` 218 px with `scrollHeight` 412 px and a working internal
scrollbar.

Fix: `h-full` applies at every width. Only the two-column layout and
`auto-rows-fr` remain behind `2xl:`.

### 12.3 Not Fixed — Referred To The Register

`_scada_overlay` executes `select(Weather)` with no time bound and materialises
every row into the ORM identity map. On the 314 MB local development database,
under concurrent memory pressure, this raised a `MemoryError` and terminated
the backend process during validation. It is a scalability defect, not a
correctness defect, and it was deliberately left unfixed inside the release
freeze. It must be bounded before any production data volume.

### 12.4 Verification

```powershell
venv\Scripts\python.exe -m pytest -q
```

Result: 247 tests pass. The suite was 246 before this work; one regression test
was added in `test_demo_replay_service.py`.

Frontend: 13 tests pass in 5 files, and the TypeScript and Vite production
build passes.
