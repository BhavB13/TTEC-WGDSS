# Testing and Validation

## 1. Purpose

This document defines WGDSS test evidence and acceptance checks.

Passing tests do not approve operational policy.

T&TEC must approve production acceptance limits.

## 2. Test Status Terms

| Term | Meaning |
| --- | --- |
| Automated | A repository test runs without manual review. |
| Manual | A person performs and records the check. |
| Proposed | The repository does not contain the test. |
| Requires confirmation | T&TEC must define the acceptance value or method. |

## 3. Test Technology

Backend:

- pytest.
- pytest-asyncio.
- Ruff essential error and undefined-name checks.
- pip-audit dependency vulnerability checks.
- FastAPI test utilities.
- SQLite test databases.

Frontend:

- Vitest.
- jsdom.
- Testing Library.
- TypeScript strict unused-declaration checks.
- npm dependency vulnerability checks.

Continuous integration:

- GitHub Actions.
- Python 3.12.
- Node.js 22.

## 4. Verified Commands

### 4.1 Backend

From `backend`:

```powershell
.\venv\Scripts\python.exe -m ruff check app scripts tests
.\venv\Scripts\python.exe -m pip_audit -r requirements.txt
.\venv\Scripts\python.exe -m pytest -q
```

Migration check:

```powershell
.\venv\Scripts\python.exe -m alembic check
```

Clean migration check:

```powershell
$env:DATABASE_URL = "sqlite:///./ci-migration.db"
.\venv\Scripts\python.exe -m alembic upgrade head
.\venv\Scripts\python.exe -m alembic check
```

Use only a dedicated test database.

### 4.2 Frontend

From `frontend`:

```powershell
npm ci
npm audit --audit-level=high
npm run typecheck
npm test
npm run build
```

The build runs:

1. `tsc --noEmit`.
2. `vite build`.

## 5. Current Test Evidence

On 2026-07-29, after the source-code review recorded in
[CodeReviewFindingsAndFixes.md](CodeReviewFindingsAndFixes.md):

- 227 backend tests passed.
- 13 frontend tests passed in 5 files.

The 2026-07-27 run reported 217 backend tests. Eleven tests were added by the
review and one obsolete v1-artifact test was removed.

The backend emitted NumPy and joblib deprecation warnings.

The warnings did not fail the suite.

The count can change.

Use the current CI result as the release record.

## 6. Unit Tests

### 6.1 Current backend coverage

Unit and focused service tests cover:

- Weather normalization and provider behavior.
- Weather caching and fallback.
- Weighted weather aggregation.
- Grid normalization.
- SCADA parsing.
- SCADA interval alignment.
- Calendar and feature engineering.
- Forecast baselines and candidates.
- Risk probability.
- Capacity-plan selection.
- Recommendation rules.
- Model artifact validation.

### 6.2 Current frontend coverage

Component tests cover:

- Demand charts.
- Replay chart data and tooltips.
- Scenario comparison.
- Dashboard navigation.
- Live SCADA upload settings.

### 6.3 Unit-test gaps

- Map layer components.
- Wind animation.
- Header stale-state combinations.
- Full keyboard behavior.
- Operator acknowledgement and override because they are not implemented.

## 7. Integration Tests

Current integration-style tests cover:

- Dashboard service aggregation.
- Forecast orchestration.
- Historical import through aligned snapshots.
- Replay forecast storage.
- Batch SCADA ingestion.
- Frozen model inference.
- Capacity planning from risk evidence.
- Isolated Live SCADA Test sessions.

Missing integration tests include:

- PostgreSQL.
- A production web server.
- An approved identity provider.
- A real secrets manager.
- A live weather contract in CI.
- A live SCADA or OSI source.
- A central log system.

## 8. API Tests

Current API tests cover:

- Health.
- Capacity-plan evaluation.
- Live SCADA experiment routes.
- Dashboard behavior through service tests and frontend mocks.

Required API assertions:

- Response schema is valid.
- Units match the field contract.
- Timestamps include a clear timezone interpretation.
- Error responses do not expose secrets or private paths.
- Unsupported input returns a controlled client error.
- No API route writes to SCADA or generation equipment.

API test gaps:

- Authentication and authorization.
- Rate limiting.
- Full route-contract snapshots.
- Concurrent request behavior.
- Production proxy behavior.

## 9. Database Tests

Current tests and CI cover:

- SQLAlchemy behavior with SQLite.
- Alembic upgrade to head.
- Alembic schema check.
- Import deduplication.
- Snapshot persistence.
- Forecast-result persistence.
- Replay state.

Missing tests:

- PostgreSQL schema upgrade.
- PostgreSQL transaction behavior.
- Connection-pool behavior.
- Production backup.
- Production restore.
- Retention and archive jobs.
- Migration under production-scale data.

## 10. Frontend Tests

Current tests cover:

- Initial dashboard rendering.
- Tab navigation.
- Replay play and step.
- Replay date seeking.
- Chart series.
- Chart tooltips.
- Scenario comparison.
- Live SCADA upload options.

Required manual viewport checks:

- 1366 by 768.
- 1920 by 1080.
- Narrow tablet width.
- Browser zoom at 90 percent.
- Browser zoom at 100 percent.
- Browser zoom at 110 percent.

Confirm:

- No horizontal page scrollbar.
- No clipped card.
- No hidden operational label.
- Internal panel scrolling remains usable.
- The map remains visible.
- Charts resize.
- Tooltips remain inside the viewport.

## 11. Machine-Learning Tests

Current tests cover:

- Chronological split.
- Training and simulated-live period separation.
- Feature availability.
- Target-hour history.
- Baseline comparison.
- Model candidate selection.
- Prediction bounds.
- Frozen artifact export and load.
- Artifact metadata.
- Frozen inference.
- Replay forecast behavior.
- Target perturbation integrity.

Required model checks:

1. Confirm training ends on or before 2026-05-31 for the current release.
2. Confirm June rows do not enter fitted preprocessing.
3. Confirm no future target enters a feature.
4. Confirm exact feature order.
5. Confirm the artifact hash.
6. Compare every horizon with its selected baseline.
7. Record holdout Mean Absolute Error (MAE).
8. Record holdout Root Mean Squared Error (RMSE).
9. Record Mean Absolute Percentage Error (MAPE).
10. Record peak-demand error.
11. Record prediction interval coverage.
12. Record residual uncertainty.
13. Run the frozen-model integrity audit.

The current candidate gate requires a 2 percent improvement on both MAE and
RMSE.

This is an implemented project rule.

It is not an approved T&TEC production threshold.

Missing model tests:

- Weighted Absolute Percentage Error release gate.
- Error acceptance by hour.
- Error acceptance by temperature band.
- Drift alarm.
- Model registry promotion.
- Automated rollback.
- Dependency-manifest reproduction.

## 12. Data-Quality Tests

Current checks cover:

- Required fields.
- Numeric parsing.
- Impossible negative aggregate grid values.
- Duplicate files.
- Duplicate rows.
- Source hashes.
- Missing tags.
- Quality values.
- Irregular intervals.
- Hourly coverage.
- Duration-weighted alignment.
- Gaps.
- Future records.
- Cross-source reconciliation.
- Source provenance.

Acceptance must confirm:

- Raw values remain unchanged.
- Cleaned values retain a raw reference.
- Duplicate records do not affect one hourly value twice.
- Missing values remain visible.
- Gaps do not become silent interpolation.
- A bad-quality value does not become a good value.
- Unit conversion uses an approved mapping.

## 13. SCADA Tests

Current tests cover:

- CSV import.
- Archive import.
- Excel snapshot parsing.
- Timestamp normalization.
- Duration-weighted alignment.
- Snapshot construction.
- Batch ingestion.
- Replay.
- Source availability time.
- Missing required tags.
- Experiment isolation.

Required production tests:

- Approved tag mapping.
- Approved engineering units.
- Approved quality mapping.
- Native source cadence.
- Late revisions.
- Backfills.
- Source watermark.
- Stale-data alarm.
- Connection recovery.
- Read-only permissions.

The current files are historical exports.

They are not a live SCADA stream.

## 14. OSI Tests

The repository contains a fail-closed historian-provider test.

It confirms that configuration cannot activate a missing transport.

No OSI transport exists.

Future OSI contract tests must cover:

- Authentication.
- Certificate validation.
- Read-only authorization.
- Allowed tags or Asset Framework attributes.
- Recorded values.
- Interpolated values when approved.
- Summary values when approved.
- Digital states.
- Quality flags.
- Pagination.
- Query limits.
- Timestamp semantics.
- Retry behavior.
- Watermark.
- Stale data.
- Backfill and revision behavior.
- Audit logging.

Run these tests in an approved non-production OSI environment.

## 15. End-to-End Tests

No automated browser end-to-end suite exists.

A future suite should cover:

1. Start the application.
2. Load a dashboard snapshot.
3. Change tabs.
4. Select a replay date.
5. Step the replay.
6. Inspect forecast and observed boundaries.
7. Open map layers.
8. Evaluate a capacity plan.
9. Run a non-sensitive Live SCADA Test fixture.
10. Verify stale and unavailable states.
11. Verify advisory-only labels.

The suite must not connect to a production OT system.

## 16. Performance Tests

No load or performance suite exists.

Required measures include:

- Dashboard snapshot response time.
- Health response time.
- Concurrent dashboard users.
- Weather-provider timeout behavior.
- Large historical import duration.
- Batch ingestion duration.
- Frozen model inference duration.
- Database query duration.
- Frontend first render.
- Map first render.
- Chart interaction time.

Production targets require confirmation.

Record:

- Test hardware.
- Data volume.
- Concurrent users.
- Warm or cold cache.
- Median.
- 95th percentile.
- Maximum.
- Failure count.

## 17. Security Tests

CI now runs Python and npm dependency vulnerability gates and Ruff source
checks. This is a partial security gate. It is not a complete security test.

Required tests include:

- Dependency vulnerability scan.
- Static application security test.
- Secret scan.
- Container or host scan when packaging exists.
- Dynamic API security test.
- Upload archive-bomb test.
- Upload malware scan.
- Path traversal test.
- Authentication test.
- Authorization test.
- Session test.
- CORS test.
- Security-header test.
- TLS configuration test.
- Model artifact hash test.
- Dataset hash test.
- Log-redaction test.

Do not run intrusive tests against OT infrastructure without written approval.

## 18. Failover Tests

Current tests cover weather fallback and provider caching.

The historian provider fails closed.

Missing failover tests include:

- Production weather-provider outage.
- Database loss.
- Database recovery.
- Stale SCADA.
- OSI connection loss.
- Certificate expiry.
- Central log loss.
- Model artifact loss.
- Corrupt model artifact.
- Multi-worker cache behavior.
- Production backup restore.

## 19. User Acceptance Tests

User Acceptance Testing (UAT) is proposed.

Control Engineers should verify:

- Terms are clear.
- Units are correct.
- Times are correct.
- Data mode is clear.
- Source and quality are visible.
- Forecast and observed values are separate.
- Risk meaning is clear.
- Suggestions are advisory.
- Warnings are visible.
- Map and chart controls are usable.
- The interface works at control-room resolution.

Use approved non-production data.

Record each finding and disposition.

## 20. Operational Acceptance Tests

Operational acceptance is proposed.

It must include:

- Read-only SCADA or OSI proof.
- Source tag approval.
- Unit approval.
- Quality mapping approval.
- Stale-data alarm approval.
- Forecast accuracy approval.
- Risk policy approval.
- Generation-block approval.
- Operator procedure approval.
- Security approval.
- Backup and restore evidence.
- Monitoring and escalation evidence.
- Rollback exercise.

Passing software tests does not replace operational approval.

## 21. Acceptance Criteria

### 21.1 Values and units

| Criterion | Required evidence |
| --- | --- |
| Source value accuracy | Approved samples match the source within `<APPROVED_TOLERANCE>` |
| Unit accuracy | Each field maps to an approved engineering unit |
| Derived value accuracy | Formula, inputs, and rounding are traceable |
| Null handling | Missing data remains unavailable or degraded |

### 21.2 Timestamp accuracy

| Criterion | Required evidence |
| --- | --- |
| Source time | Source timestamp is preserved |
| Local display | Trinidad and Tobago local time is correct |
| Availability time | Forecast uses only evidence available by issue time |
| Alignment | Irregular intervals use the approved method |
| Tolerance | Timestamp mismatch stays within `<APPROVED_TIME_TOLERANCE>` |

### 21.3 Data freshness

| Criterion | Required evidence |
| --- | --- |
| Age calculation | Source age uses source or availability time as approved |
| Stale limit | Per-field limit is configured |
| Stale display | Dashboard shows a text warning |
| Fail-safe behavior | Decision output becomes degraded or unavailable |

### 21.4 Forecast accuracy

| Criterion | Required evidence |
| --- | --- |
| Baseline comparison | Accepted model beats the approved baseline rule |
| Horizon evidence | MAE and RMSE exist for +1h through +6h |
| Peak evidence | Peak-demand error is recorded |
| Interval evidence | Coverage is recorded |
| Production threshold | `<APPROVED_FORECAST_LIMITS>` |

### 21.5 Risk-score stability

| Criterion | Required evidence |
| --- | --- |
| Continuous output | Probability can use values between 0 and 1 |
| Monotonic TRA behavior | Higher TRA does not raise risk with other inputs fixed |
| Monotonic demand behavior | Higher demand does not lower risk with other inputs fixed |
| Uncertainty behavior | Higher uncertainty does not create false confidence |
| Calibration | Brier and calibration evidence meet `<APPROVED_LIMIT>` |

### 21.6 Suggestion correctness

| Criterion | Required evidence |
| --- | --- |
| Lead time | A block has no effect before its lead time |
| Block limit | A plan does not exceed the approved startable count |
| Baseline separation | A proposed plan does not change no-action risk |
| Availability | Restricted or unavailable units are not proposed |
| Advisory boundary | No suggestion triggers a control action |

The current planner cannot test outage or maintenance exclusion.

Those inputs are not implemented.

### 21.7 API reliability

| Criterion | Required evidence |
| --- | --- |
| Availability | `<APPROVED_SERVICE_LEVEL>` |
| Response time | `<APPROVED_RESPONSE_TIME>` |
| Schema | Versioned response validates |
| Failure | Controlled status and no sensitive data |
| Concurrency | `<APPROVED_CONCURRENT_USERS>` |

### 21.8 Dashboard consistency

| Criterion | Required evidence |
| --- | --- |
| One snapshot | Values in one render use one snapshot identifier |
| Source labels | Every operational view identifies its source |
| Time labels | Every operational view identifies its period |
| Mode labels | Replay, simulated, observed, forecast, and experiment remain separate |
| Units | Repeated values use the same unit and rounding rule |

### 21.9 Model reproducibility

| Criterion | Required evidence |
| --- | --- |
| Dataset | Version or exact hashes recorded |
| Code | Commit recorded |
| Dependencies | Exact environment recorded |
| Features | Exact order and fitted preprocessing stored |
| Artifact | Hash recorded and verified |
| Output | Repeated inference matches within `<APPROVED_NUMERIC_TOLERANCE>` |

### 21.10 Read-only SCADA and OSI

| Criterion | Required evidence |
| --- | --- |
| Identity | Dedicated read-only service identity |
| Permissions | No write or control permission |
| Interface | Only approved read methods |
| Network | Approved one-way application access path |
| API | No control route |
| Test | Attempted write is denied and audited |

## 22. Requirements-to-Tests Traceability

| Test ID | Requirement | Current test evidence | Status |
| --- | --- | --- | --- |
| TST-001 | Dashboard snapshot aggregation | `backend/tests/test_dashboard_service.py` | Automated |
| TST-002 | Weather provider fallback | `backend/tests/test_weather_service.py` | Automated |
| TST-003 | Weighted weather fields | `backend/tests/test_temperature_aggregation.py` | Automated |
| TST-004 | Grid provider contract | `backend/tests/test_grid_service.py` | Automated |
| TST-005 | Batch SCADA provider | `backend/tests/test_batch_scada_grid_provider.py` | Automated |
| TST-006 | Historian fails closed | `backend/tests/test_historian_grid_provider.py` | Automated |
| TST-007 | Raw SCADA import and deduplication | `backend/tests/test_scada_import_service.py` | Automated |
| TST-008 | Irregular interval alignment | `backend/tests/test_scada_alignment_service.py` | Automated |
| TST-009 | Hourly SCADA snapshots | `backend/tests/test_scada_snapshot_service.py` | Automated |
| TST-010 | Replay and as-of behavior | `backend/tests/test_demo_replay_service.py` | Automated |
| TST-011 | Cutoff-safe forecast features | `backend/tests/test_forecast_dataset_service.py` | Automated |
| TST-012 | Candidate and baseline selection | `backend/tests/test_demand_forecast_model_service.py` | Automated |
| TST-013 | Frozen model package | `backend/tests/test_frozen_model_artifact_service.py` | Automated |
| TST-014 | Frozen runtime inference | `backend/tests/test_frozen_snapshot_model_service.py` | Automated |
| TST-015 | Continuous capacity risk | `backend/tests/test_risk_probability_engine.py` | Automated |
| TST-016 | Aggregate capacity plan | `backend/tests/test_capacity_planning_service.py` | Automated |
| TST-017 | Capacity-plan API | `backend/tests/test_capacity_plan_api.py` | Automated |
| TST-018 | Experiment parsing and isolation | `backend/tests/test_excel_snapshot_scada_provider.py`, `test_live_scada_experiment_service.py` | Automated |
| TST-019 | Experiment upload API | `backend/tests/test_live_scada_experiment_api.py` | Automated |
| TST-020 | Dashboard workspaces and replay controls | `frontend/src/pages/Dashboard.test.tsx` | Automated |
| TST-021 | Forecast chart behavior | `frontend/src/components/DemandForecastChart.test.tsx` | Automated |
| TST-022 | Replay chart and tooltips | `frontend/src/components/ReplayLoadChart.test.tsx` | Automated |
| TST-023 | Live SCADA upload controls | `frontend/src/components/LiveScadaTest.test.tsx` | Automated |
| TST-024 | Production PostgreSQL | No test | Proposed |
| TST-025 | Live OSI read-only contract | Fail-closed boundary only | Proposed |
| TST-026 | Authentication and authorization | No test | Proposed |
| TST-027 | End-to-end browser workflow | No test | Proposed |
| TST-028 | Accessibility | No test | Proposed |
| TST-029 | Performance and load | No test | Proposed |
| TST-030 | Backup and restore | No production test | Proposed |
| TST-031 | Outage and maintenance exclusion | Inputs not implemented | Proposed |
| TST-032 | Operator acknowledgement and override | Functions not implemented | Proposed |

## 23. Release Validation

Before release:

1. Review `git status`.
2. Review the complete diff.
3. Confirm that no secret is tracked.
4. Run backend tests.
5. Run Alembic upgrade and check.
6. Run frontend tests.
7. Run the frontend build.
8. Start the backend.
9. Check `/api/v1/health`.
10. Request `/api/v1/dashboard/snapshot`.
11. Start the frontend.
12. Test every workspace.
13. Test replay controls.
14. Test one valid and one invalid replay date.
15. Test a non-sensitive Live SCADA fixture.
16. Record the model version and hash.
17. Record the database migration head.
18. Record known warnings.
19. Record the rollback target.
20. Obtain required approvals.

## 24. Acceptance Evidence

Store:

- Git commit and tag.
- CI run.
- Backend test output.
- Frontend test output.
- Migration head.
- Visual review.
- Accessibility review.
- Security review.
- Model artifact hash.
- Dataset hashes.
- Forecast validation report.
- Risk-policy approval.
- Grid Operations approval.
- SCADA and OSI read-only evidence.
- Backup and restore report.
- Release owner.
- Approvers.
- Rollback target.

## 25. Remaining Confirmations

T&TEC must define:

1. Value tolerances.
2. Timestamp tolerances.
3. Stale-data limits.
4. Forecast acceptance limits.
5. Risk calibration limits.
6. Suggestion acceptance rules.
7. API service levels.
8. Performance targets.
9. Concurrent user target.
10. Accessibility standard.
11. Security-test scope.
12. UAT owner.
13. Operational acceptance owner.
14. Evidence retention.
