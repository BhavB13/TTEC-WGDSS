# Final Audit and Handoff Report

## 1. Scope

This report records the repository audit completed on 2026-08-04. The audit
covered the frontend, backend, database, API, weather providers, SCADA and OSI
boundaries, import paths, forecasting, capacity risk, configuration, scripts,
tests, dependencies, local artifacts, and documentation.

The audit preserved forecasting, risk, recommendation, and import behavior.
It did not add live SCADA or OSI access. WGDSS remains read-only and advisory.

## 2. Files and Code Removed

Confirmed removals:

| Removed item | Reason and evidence |
| --- | --- |
| `backend/var/models/wgdss-demand-v5.joblib.pre-v3.bak` | Unreferenced 19.5 MB pre-v3 backup. Runtime uses the ignored, hash-pinned schema-v3 artifact. |
| `frontend/src/utils/probability.ts` | No source or test import referenced `formatRiskProbability`. |
| Five dashboard-derived wrappers in `frontend/src/services/api.ts` | No caller referenced `getCurrentWeather`, `getForecast`, `getGridStatus`, `getRecommendation`, or `getProbability`. The active dashboard uses `getDashboardSnapshot`. |
| `docs/APIContract.md` | Superseded by source-verified `APIReference.md`. |
| `docs/BackendArchitecture.md` | Superseded by `SystemArchitecture.md` and `TechnicalComponentInventory.md`. |
| `docs/FrontendArchitecture.md` | Superseded by `FrontendGuide.md`. |
| `docs/RecommendationEngine.md` | Superseded by `RiskAndSuggestionLogic.md`. |
| `docs/RecommendationRules.md` | Superseded by `RiskAndSuggestionLogic.md`. |
| `docs/SystemComponentFileMap.md` | Superseded by `TechnicalComponentInventory.md`. |

The audit also removed unused Python imports, one duplicate Open-Meteo pressure
mapping, and one unused weather-provider local value. These changes do not
alter the documented contracts.

`backend/.env` was removed from Git tracking. The local file remains on the
developer machine and is ignored. It contains deployment configuration and
must not be part of a source handoff.

The audit did not remove compatibility routes, mock providers, replay code,
historian interfaces, schemas, models, migrations, or import scripts. Runtime,
tests, documentation, or an approved future extension boundary still uses
those items.

## 3. Dependencies Changed

Backend:

- Removed unused `pandas` from `backend/requirements.txt`.
- Pinned the tested direct runtime and test dependency set.
- Added `ruff==0.16.1` for deterministic Python lint checks.
- Added `pip-audit==2.10.1` for dependency vulnerability checks.
- Added `backend/pyproject.toml` with the handoff lint policy.

Frontend:

- Removed direct platform-specific esbuild and Rollup packages. Vite installs
  them as optional transitive dependencies for the active host.
- Removed unused direct `@types/node`.
- Updated PostCSS and Nano ID through `npm audit fix`.
- Added `npm run typecheck` with unused-symbol checking.
- Kept the lock file as the installation source for `npm ci`.

Security audits reported no known vulnerabilities for the pinned Python
runtime requirements or the npm dependency tree at audit time.

### 3.1 Documentation changed

- Rewrote the root `README.md` as the primary setup and technical handoff
  guide.
- Added exact tested tool versions, host requirements, safe environment
  examples, Windows and Unix procedures, migrations, ports, health checks,
  model and sample-data boundaries, failure behavior, and ownership slots.
- Reconciled the documentation index, installation guide, runbooks, testing
  evidence, known risks, architecture references, and component inventory.
- Redirected references to the canonical API, architecture, frontend, risk,
  and component documents before removing six confirmed duplicates.
- Verified 55 Markdown files and found no broken relative links.

## 4. Tests Added, Repaired, or Removed

Added or repaired:

- Added a regression assertion to
  `backend/tests/test_scada_replay_forecast_service.py` for source-cursor lookup
  across all six forecast horizons.
- Added a regression assertion to `backend/tests/test_demo_replay_service.py`
  that verifies replay weather queries contain lower and upper timestamp
  bounds.
- Added backend lint and Python dependency audit to continuous integration.
- Added frontend dependency audit and strict TypeScript checking to continuous
  integration.

No test was removed. A failing test was not hidden or deleted.

## 5. Confirmed Defects and Security Risks

### 5.1 Defect fixed

`ScadaReplayForecastService.forecasts_for_source_cursor()` referenced the
undefined `_local_naive` name. It now uses the shared
`app.services.trinidad_time.local_naive` helper. The new regression check
exercises the fixed path.

### 5.2 Replay query fixed

`DemoReplayService._scada_overlay()` loaded the complete weather table before
filtering it in memory. It now applies the replay source-year and month bounds
in SQL. This reduces cold snapshot work without changing replay selection or
forecast mathematics.

### 5.3 Security cleanup

- The tracked local `backend/.env` entry was removed from source control.
- A search found no committed private-key marker, credential assignment, or
  API secret in the audited tracked source.
- Personal source paths in `LIVE_SCADA_SNAPSHOT_EXPERIMENT.md` were replaced
  with neutral placeholders.
- Generated model files, databases, uploads, sessions, caches, and database
  sidecars are covered by `.gitignore`.
- `.gitattributes` defines LF for repository text and CRLF checkout rules for
  Windows command and PowerShell files. Tracked text received a one-time LF
  normalization so line endings do not create repository-wide false changes.

### 5.4 Open production risks

- Authentication and authorization are not implemented.
- TLS termination, a reverse proxy, and a secret store are not implemented.
- Live SCADA and OSI transport are not implemented.
- Production PostgreSQL, backup, and restore are not validated.
- Central metrics, alert routing, and incident integration are not implemented.
- Grid policy values and source semantics remain unconfirmed.
- Public weather and map services have no T&TEC service-level agreement.

Do not expose this build to an untrusted network.

## 6. Validation Results

| Validation | Command or method | Result |
| --- | --- | --- |
| Backend lint | `python -m ruff check app scripts tests` | PASS |
| Python dependency audit | `python -m pip_audit -r requirements.txt` | PASS; no known vulnerabilities |
| Backend suite | `python -m pytest -q` | PASS; 247 tests |
| Backend warnings | pytest warning summary | 1,812 joblib/NumPy 2.5 deprecation warnings |
| Clean SQLite migration | `alembic upgrade head`, `current`, and `check` against a new database | PASS; head `4e1f2a3b5c84`; no new operations |
| Frontend locked install | `npm ci` | PASS; 258 packages |
| Frontend dependency audit | `npm audit --audit-level=high` | PASS; 0 vulnerabilities |
| Strict TypeScript | `npm run typecheck` | PASS |
| Frontend suite | `npm test` | PASS; 13 tests in 5 files |
| Production frontend build | `npm run build` | PASS; Vite 6.4.3 |
| Clean Python 3.12 package set | Exact pinned environment import and `pip check` | PASS; all 15 OpenAPI paths loaded; no broken requirements |
| Frozen artifact audit | `audit_frozen_forecast_integrity.py --stride-hours 24` | PASS; read-only and cutoff-safe evidence checks |
| Runtime API | Fresh Uvicorn instance on audit port | PASS; health and dashboard snapshot returned HTTP 200 |
| Runtime frontend | Fresh Vite instance on audit port | PASS; root returned HTTP 200 |
| Environment parity | Compared all `Settings` fields with `backend/.env.example` | PASS; 106 exact keys, no missing or extra keys |
| Documentation links | Checked 55 Markdown files | PASS; no broken relative links |
| Sensitive marker scan | Private-key, common token, and personal-path patterns | PASS; no tracked match |

Cold dashboard snapshots took between 19.25 and 31.70 seconds while external
weather data and replay evidence initialized. Repeated warm requests took
between 3.31 and 4.43 seconds. The old five-second cold-load objective is not
met by the audited host. The frontend has a bounded request timeout and
stale-snapshot fallback, but production performance needs a defined target and
load test.

The audit started both services and checked HTTP behavior. It did not repeat
the tagged release's complete 1366 x 768 visual workspace review because no
browser-automation runtime is included in the repository. The frontend tests
and production build passed. The release record contains the previous manual
visual evidence.

## 7. Model Validation Result and Limit

The frozen artifact hash matched:

```text
52c5c7363837a9d4d6c030c71319650a3480c448f9e29bf2c062e5873507bacf
```

The read-only audit used 23 unseen June issue times at a 24-hour stride. It
confirmed that the artifact training period ended on 2026-05-31, that snapshot
data did not enter training, and that preprocessing was not refit.

The model beat persistence at every horizon. It did not beat the same-hour-
yesterday baseline at every longer horizon. At horizons 3, 5, and 6, the
same-hour-yesterday MAE was equal to or lower than the model MAE in this small
audit sample. This artifact remains a technically validated prototype. It is
not operationally approved. The sample does not prove production accuracy.

## 8. Remaining Limitations and Unvalidated Areas

The following items need external systems or approved evidence:

- Live T&TEC SCADA and AspenTech OSI connectivity.
- VPN, firewall, certificate, service-account, and corporate-network checks.
- Production PostgreSQL installation, migrations, backup, restore, failover,
  retention, and performance.
- Live provider failover under an actual external outage. Unit and integration
  tests cover fallback decisions; external service behavior is outside the
  repository.
- Production data volume, concurrency, response-time, and availability tests.
- Final browser support matrix and accessibility acceptance.
- Formal model approval against a permanently untouched, representative test
  period.
- Production drift, residual calibration, and prediction interval monitoring.
- Centralized security, logging, alerting, and incident response.

Four ignored test-temporary directories on the audited Windows host have
restrictive local access-control entries. They are not tracked and are excluded
from a handoff package. A workstation administrator can remove them after
confirming that no test process owns them.

## 9. Required Confirmations

### T&TEC and Grid Operations

- Demand, Total Available, TRA, spin, corrected-spin, and temperature meanings.
- Engineering units and accepted ranges.
- Reserve target, generation-need bands, and escalation policy.
- Aggregate or unit roster, capacities, availability, outages, constraints,
  startup time, synchronization time, ramp time, and shutdown policy.
- Advisory wording, acknowledgement, override, and audit requirements.

### SCADA and OSI owners

- Approved read-only interface and product/version.
- Point or Asset Framework mappings.
- Source timestamps, time zone, interval semantics, revisions, and backfills.
- Accepted quality codes and stale-data limit.
- Query limits, pagination, certificates, firewall path, and service identity.

### Cybersecurity

- Identity provider, roles, sessions, and access review.
- Network zones, TLS, certificates, secret management, audit retention, and
  vulnerability-management process.
- Dataset and model transfer, signing, hash approval, and malware scanning.

### Database and platform owners

- PostgreSQL version and topology.
- Backup, restore, retention, recovery targets, monitoring, and escalation.
- Deployment platform, process supervision, reverse proxy, DNS, and release
  rollback.

## 10. Clean Installation Status

A clean Python 3.12 environment with the pinned dependency set passed import,
dependency consistency, OpenAPI generation, and clean-database migration. A
locked frontend `npm ci` install passed audit, test, type-check, and build.

This proves the local and continuous-integration setup path. It does not prove
the missing production infrastructure. A receiving team must repeat the
Handover Checklist on its target host and record the host, versions, hashes,
results, and approvers.

## 11. Handoff Decision

The repository is suitable for developer handoff as a reproducible advisory
prototype after review and commit of this audit. It is not approved for live
operations. Create a new release tag only after the receiving team reviews this
report, accepts the open decisions, receives the approved model and datasets
through a separate controlled channel, and repeats the validation checklist.
