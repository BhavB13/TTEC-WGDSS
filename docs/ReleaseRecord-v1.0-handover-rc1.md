# Release Record — v1.0-handover-rc1

Record date: 2026-08-03

Release state: **RELEASE CANDIDATE FOR TECHNICAL HANDOVER**

This is not an operational release. It is not approved for production or for
control-room decision use. See
[NotImplementedRegister.md](NotImplementedRegister.md) for everything this
release does not contain.

## 1. Release Identity

| Field | Value |
| --- | --- |
| Repository | `https://github.com/BhavB13/TTEC-WGDSS.git` |
| Release branch | `main` |
| Release tag | `v1.0-handover-rc1` |
| Code-freeze commit | `bf488dc3d87b7f27e4bd7e2248f02f96ea34e349` — the last commit that changes application code |
| Tagged commit | The documentation commit that carries this record. Resolve it with `git rev-list -n 1 v1.0-handover-rc1`. The exact SHA is also written into the annotated tag message. |
| Merged from | `experiment/live-scada-snapshot` (fast-forward, no merge commit) |

A tagged tree cannot contain its own commit SHA. Every validation result in
section 3 was executed against the code-freeze commit `bf488dc`. The tagged
commit adds documentation only and changes no application code, so the
evidence applies unchanged.
| Working tree at tag | Clean. No modified, staged, or untracked files. |
| Alembic head | `4e1f2a3b5c84` |
| Model version | `demand-forecast-v5.0` |
| Model artifact schema | `wgdss-frozen-demand-model-v3` |
| Model artifact SHA-256 | `52c5c7363837a9d4d6c030c71319650a3480c448f9e29bf2c062e5873507bacf` |
| Model artifact size | 2,014,243 bytes |
| Model approval state | `TECHNICALLY_VALIDATED_PROTOTYPE` |
| Frontend `package-lock.json` SHA-256 | `df4cbd2d5347def1cef75835b7d3df32238145c57e2fa2bcdff0737d1b8a01d6` |
| Rollback target | `pre-scada-baseline` |

The model artifact is Git-ignored. It must be transferred separately and its
SHA-256 recalculated by the receiving team before startup.

## 2. Validation Environment

| Field | Value |
| --- | --- |
| Operating system | Microsoft Windows 11 Home (10.0.26200) |
| Python | 3.13.2 (`backend/venv`) |
| Node.js | v22.22.3 |
| npm | 10.9.8 |
| Database | SQLite (local development default) |
| Grid provider | `mock` |
| Replay mode | `historical_replay`, June 2026 OSI trend exports |

**Deviation:** CI pins Python 3.12; this validation ran on Python 3.13.2. The
suite passes on both, but the receiving team must fix one approved runtime
version. Tracked as `NI-OPS-03`.

## 3. Validation Results

All checks below were executed against the release commit.

| # | Check | Command | Result |
| --- | --- | --- | --- |
| 1 | Backend test suite | `venv\Scripts\python.exe -m pytest -q` | **247 passed**, 0 failed, 0 skipped, 1,812 warnings, 124.88 s |
| 2 | Alembic upgrade, clean database | `alembic upgrade head` on an empty SQLite file | **PASS** — 22 migrations applied from base to `4e1f2a3b5c84` |
| 3 | Alembic schema check | `alembic check` | **PASS** — "No new upgrade operations detected" |
| 4 | Frontend test suite | `npm test` | **13 passed** in 5 files, 0 failed |
| 5 | Frontend production build | `npm run build` (`tsc --noEmit` then `vite build`) | **PASS** — 96 modules, 0 TypeScript errors |
| 6 | Model artifact integrity | SHA-256 of `backend/var/models/wgdss-demand-v5.joblib` | **PASS** — matches the pinned `FROZEN_DEMAND_MODEL_ARTIFACT_SHA256` |
| 7 | FastAPI startup | `uvicorn app.main:app` | **PASS** — replay dataset ready (8,760 hourly observations); artifact preload `READY` with hash confirmed before deserialization |
| 8 | Health endpoint | `GET /api/v1/health` | **PASS** — HTTP 200, database healthy, all weather providers configured, cost mode `zero_cost` |
| 9 | Dashboard snapshot smoke test | `GET /api/v1/dashboard/snapshot` | **PASS** — HTTP 200, 304,166 bytes |
| 10 | Browser check, control-room resolution | 1366 x 768, all seven workspaces | **PASS** — no document scroll on any workspace, no console errors |

### 3.1 Backend suite detail

247 tests passed. The count is 246 at the previous record plus one regression
test added by this release (see section 5.1).

Warnings: 1,812, all the same `DeprecationWarning` raised inside
`joblib/numpy_pickle.py` — "Setting the shape on a NumPy array has been
deprecated in NumPy 2.5". They originate in `joblib`, not in WGDSS source, and
they do not fail the suite. They will require a `joblib` upgrade when NumPy
removes the behaviour. No test was skipped, xfailed, or deselected.

### 3.2 Migration detail

The clean-database upgrade applied every migration in order from base:

`87c46bdfdad4` → `b318a8cf1210` → `c28f0a6d1b6e` → `d6f785a7bb63` →
`e2bc4a71df90` → `f3a7b8c9d0e1` → `a4d19e7c2b6f` → `b6e2c4d9a8f1` →
`c7f4e1a2d9b0` → `d8a5f7c3e1b2` → `e9b6a8d4f2c3` → `fa17c2d9b4e1` →
`fb28d3e0c5f2` → `fc39e4f1d6a3` → `fd4a5b2c7e19` → `fe5b6c3d8a20` →
`ff6c7d8e9a30` → `0a7b8c9d1e40` → `1b8c9d0e2f51` → `2c9d0e1f3a62` →
`3d0e1f2a4b73` → `4e1f2a3b5c84` (head)

`alembic check` then reported no drift between the models and the schema.

This is SQLite evidence only. PostgreSQL migration behaviour is untested —
`NI-OPS-01` and `NI-TST-01`.

### 3.3 Dashboard snapshot evidence

The snapshot returned every documented section: `snapshot_id`, `weather`,
`grid`, `forecast`, `probability`, `recommendation`, `calibration`,
`data_quality`, `demand_forecast`, `model_status`, `scada_status`, `replay`,
`capacity_plan`, `time_context`, `inference_provenance`.

Provenance and safety labels observed in the response:

| Field | Observed value |
| --- | --- |
| `model_status.validation_status` | `TECHNICALLY_VALIDATED_PROTOTYPE` |
| `model_status.model_version` | `demand-forecast-v5.0` |
| `model_status.feature_profile` | `demand_weather_grid_state_v5` |
| `scada_status.mode` | `historical_replay` |
| `scada_status.source_system` | `AspenTech OSI trend export` |
| `inference_provenance.data_mode` | `HISTORICAL_REPLAY` |
| `inference_provenance.source_provider` | `csv_trend_export` |
| `inference_provenance.status` | `FROZEN_MODEL_INFERENCE` |
| `inference_provenance.artifact_hash` | `52c5c736…07bacf` (matches the pin) |
| `inference_provenance.training_cutoff` | `2026-05-31T23:00:00` |
| `inference_provenance.forecast_issue_time` | `2026-06-03T15:00:00` |
| `inference_provenance.is_stale` | `false` |
| `inference_provenance.advisory_only` | `true` |
| `probability.policy_status` | `PROTOTYPE_UNCONFIRMED` |
| `capacity_plan.advisory_only` | `true` |
| `data_quality.overall_status` | `DEGRADED` |
| `data_quality.weather_status` | `SIMULATED_REPLAY` |
| `data_quality.grid_source` | `HistoricalScadaReplay` |

All six direct horizons were present and carried the frozen model version and
the `TECHNICALLY_VALIDATED_PROTOTYPE` label:

| Horizon | Forecast demand | Uncertainty |
| --- | ---: | ---: |
| +1h | 1,254.36 MW | ±22.19 MW |
| +2h | 1,224.08 MW | ±25.59 MW |
| +3h | 1,277.84 MW | ±37.08 MW |
| +4h | 1,306.13 MW | ±37.16 MW |
| +5h | 1,314.20 MW | ±37.28 MW |
| +6h | 1,259.79 MW | ±36.72 MW |

The response contained no command, setpoint, control, or dispatch-command
field. The advisory-only boundary held.

Response time: **12.3 s cold**, **1.5 s warm** (later cold starts measured
8.1 s and 19.1 s depending on machine load). See section 6.2 — this interacts
with the frontend client timeout.

### 3.4 Browser check at the approved control-room resolution

Viewport 1366 x 768. Every workspace was opened and measured.

| Workspace | Horizontal page scroll | Vertical page scroll | Clipped workspace content |
| --- | ---: | ---: | ---: |
| Operator Overview | 0 px | 0 px | 20 px |
| Grid Operations | 0 px | 0 px | 20 px |
| Weather | 0 px | 0 px | 20 px |
| Demand Forecast | 0 px | 0 px | 20 px |
| Risk Gauge | 0 px | 0 px | 10 px |
| Operational Guidance | 0 px | 0 px | 10 px |
| Analytics | 0 px | 0 px | 20 px |

No workspace produced a horizontal page scrollbar and no workspace forced the
document to scroll. Internal panel scrolling remained usable: the Station
Dispatch list reported `clientHeight` 218 px against `scrollHeight` 412 px with
`overflow-y: auto`, and the Unit Readiness list scrolled internally in the same
way.

The 10–20 px residual is a uniform baseline present on every workspace,
including workspaces this release did not change. It does not clip an
operational label. It is recorded as a cosmetic observation, not a defect.

Browser console: **no errors**.

Operational labels confirmed visible at this resolution: `HISTORICAL REPLAY`,
`SIMULATED_REPLAY`, `ADVISORY ONLY`, `csv_trend_export`, `demand-forecast-v5.0`,
`Source age 0s`.

Only 1366 x 768 was tested. 1920 x 1080, tablet width, and the 90/100/110
percent zoom checks required by `TestingAndValidation.md` section 10 were
**not** executed for this candidate.

## 4. Continuous Integration Coverage

`.github/workflows/ci.yml` runs on pushes to `main` and `codex/**`, and on
every pull request.

Covered:

- Backend `pytest -q` on Python 3.12.
- `alembic upgrade head` and `alembic check` against a clean SQLite database.
- Frontend `npm ci`, `npm test`, and `npm run build` on Node.js 22.

**Not covered by CI:**

- PostgreSQL.
- Browser end-to-end tests.
- Accessibility.
- Dependency, static, secret, or dynamic security scanning.
- Performance and load.
- Backup and restore.
- Any SCADA or OSI integration.

These gaps are tracked as `NI-TST-01` through `NI-TST-10`.

## 5. Changes In This Candidate

Four commits, applied on top of `e478329`:

| Commit | Change |
| --- | --- |
| `6ac4929` | UI density pass so the Operations, Risk, and Analytics workspaces fit 1366 x 768. Display only — no data, forecast, risk, or provenance logic changed. |
| `b97c266` | Added [NotImplementedRegister.md](NotImplementedRegister.md). |
| `1fa1cc7` | Backend defect fix — see 5.1. |
| `bf488dc` | UI regression fix — see 5.2. |

### 5.1 Defect fixed — dashboard snapshot failed at the replay window opening

**Severity: high. Found during this release validation. Was reproducible on the
current date.**

`GET /api/v1/dashboard/snapshot` returned **HTTP 500** with
`ValueError: At least 48 chronological observations are required`.

Cause: `DemoReplayService._full_day_forecast` selected a *mixed* training
history when the SCADA regime was active but fewer than 48 finalized SCADA
hours existed. That branch read demo observations starting at `replay_start`,
so within the first 48 hours of the replay window it collected too few rows and
raised an unhandled error. The same branch also violated the documented
invariant that SCADA rows are never silently mixed with synthetic fallback
values.

Reachability: `_mapped_wallclock_cursor` maps the wall-clock day-of-month onto
the replay month. On any day-of-month 3 or 4 the clock-aligned cursor lands
inside that first 48-hour span. The validation run on 2026-08-03 reproduced it
on the first request. `Reset` also lands there.

Fix: a day is treated as SCADA-backed for training only when at least
`MIN_REQUIRED_HISTORY_ROWS` finalized SCADA hours exist. Otherwise it is a day
outside complete SCADA coverage and trains on the synthetic archive under the
`simulation` label, which is the behaviour the design already documented. The
mixed branch was removed. Display overlay behaviour is unchanged.

Regression test added:
`test_full_day_forecast_opens_replay_window_without_mixed_history`.

**Open item for the owner:** during this degraded window the chart's revealed
day rows still come from the SCADA overlay while the full-day profile trains on
the synthetic archive. The profile is labelled `simulation`, so the mismatch is
disclosed rather than hidden, but the receiving team should decide whether the
opening window should instead suppress the full-day profile entirely.

### 5.2 Regression fixed — Station Dispatch clipped at 1366 x 768

Introduced by `6ac4929` and caught by the browser check in section 3.4.

The density pass moved `h-full` on the Station Dispatch list behind the `2xl:`
breakpoint. Below 1536 px the scroll container was then sized by its content
instead of its parent, so at the 1366 x 768 control-room target the list grew
past the workspace and the last stations were clipped by the workspace
`overflow-hidden` instead of scrolling.

Measured at 1366 x 768 — before: workspace overflow 203 px, list `clientHeight`
418 px against a 224 px parent. After: workspace overflow 20 px, list
`clientHeight` 218 px with `scrollHeight` 412 px and a working internal
scrollbar.

## 6. Warnings, Limitations, and Observations

### 6.1 Test warnings

1,812 `DeprecationWarning` from `joblib/numpy_pickle.py` under NumPy 2.5. Not a
WGDSS defect. Requires a `joblib` upgrade before NumPy removes the behaviour.

### 6.2 Cold snapshot time against the frontend client timeout

The frontend aborts a snapshot request after 20 seconds. Cold snapshot builds
measured 8.1 s, 12.3 s, and 19.1 s depending on machine load. During this
validation the dashboard **did** hit the 20-second timeout twice on a cold
backend and displayed "UNABLE TO LOAD DASHBOARD"; it recovered on `Retry` once
the backend cache was warm.

The margin is thin. The receiving team must either raise the client timeout,
warm the snapshot at startup, or set an approved response-time target. Tracked
under `NI-TST-05`.

### 6.3 Unbounded weather query

`DemoReplayService._scada_overlay` executes `select(Weather)` with no time
bound and materialises every row into the ORM identity map. On the 314 MB local
development database, under concurrent memory pressure, this raised a
`MemoryError` and terminated the backend process during validation. The
endpoint succeeded on a machine that was not under memory pressure.

This is a scalability defect, not a correctness defect, and it was **not fixed
in this candidate**. It must be bounded before any production data volume.
Recorded here for the receiving team.

### 6.4 Tracked environment file

`backend/.env` is tracked in Git even though `.gitignore` excludes `.env`. It
was committed before the ignore rule existed.

It contains **no credential** — only:

```dotenv
FROZEN_DEMAND_MODEL_ARTIFACT_PATH=var/models/wgdss-demand-v5.joblib
FROZEN_DEMAND_MODEL_ARTIFACT_SHA256=52c5c736…07bacf
```

The handover-checklist requirement "confirm that no credential is in Git" is
satisfied. The receiving team should still decide whether to untrack the file
so the ignore rule and the repository agree.

### 6.5 Untracked local secret — action required

`frontend/.env.local` on the development machine contains a live
`VITE_OPENWEATHER_MAP_API_KEY`. The file is correctly Git-ignored and is **not**
in the repository or in this release.

It must be excluded from any handover archive. If that key has ever been shared
or committed elsewhere, rotate it. Tracked under `NI-SEC-05`.

### 6.6 Two SQLite databases

`wgdss.db` exists at both the repository root (364 KB, stale) and in `backend/`
(314 MB, current). The active one depends on the process working directory.
This is the confusion risk already recorded in
[KnownRisksAndOpenDecisions.md](KnownRisksAndOpenDecisions.md) section 8. The
launcher and every documented command run from `backend`.

Neither file is a production backup. Neither is in the release archive.

### 6.7 Mixed line endings inflate one commit diff

The repository has no `.gitattributes` and this clone uses
`core.autocrlf=true`. `backend/app/services/demo_replay_service.py` was already
stored with mixed endings (2,318 CRLF and 183 LF lines) before this candidate.
Committing the section 5.1 fix normalised that file to CRLF, so commit
`1fa1cc7` shows a 420-line diff for a 27-line change.

Review that commit with `git diff --ignore-all-space` to see the real change.

A repository-wide normalisation was prepared and then **deliberately reverted**:
it touched 79 files and about 12,600 lines, which is unacceptable churn inside a
release freeze. The receiving team should add a `.gitattributes` and run
`git add --renormalize .` as a separate, deliberate commit after the handover.

### 6.8 Clean-machine installation rehearsal — NOT EXECUTED

A clean installation on a second machine or clean environment was **not**
performed for this candidate. It remains a required acceptance step,
`NI-TST-10`, and it must be completed by the receiving team before sign-off.

## 7. What This Record Does Not Certify

This record certifies that the software builds, migrates, starts, serves a
correctly labelled advisory snapshot, and passes its own test suite at the
release commit.

It does **not** certify:

- Forecast accuracy against any approved T&TEC limit.
- Any reserve, threshold, capacity, unit, or quality value.
- Security, network, or OT boundary approval.
- Operational or control-room acceptance.
- Production hosting, backup, restore, or monitoring.
- Any SCADA or OSI integration, which is not implemented.

Passing software tests does not replace operational approval.

## 8. Approvals

No approval has been granted for this candidate.

| Role | Name | Date | Reference |
| --- | --- | --- | --- |
| Release owner | `<UNASSIGNED>` | | |
| Application approver | `<UNASSIGNED>` | | |
| Database approver | `<UNASSIGNED>` | | |
| Model approver | `<UNASSIGNED>` | | |
| Cybersecurity approver | `<UNASSIGNED>` | | |
| Control Engineering approver | `<UNASSIGNED>` | | |
| Operational authority | `<UNASSIGNED>` | | |

Complete [HandoverChecklist.md](HandoverChecklist.md) before any of these
signatures are given.
