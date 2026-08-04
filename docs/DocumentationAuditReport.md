# Documentation Audit Report

## 1. Audit Scope

Audit date:

```text
2026-07-27
```

Audited branch:

```text
experiment/live-scada-snapshot
```

The audit inspected:

- Frontend source and package manifests.
- Backend APIs, schemas, services, providers, models, and configuration.
- Alembic migrations.
- SCADA import and alignment.
- Forecast and model services.
- Model artifact paths.
- Risk and capacity logic.
- Scripts.
- Tests.
- Continuous integration.
- Local launch files.
- Data and experiment directories.
- Existing root, `docs`, and `frontend/docs` documents.

No production code changed during this documentation phase.

The tracked backend environment example changed because it omitted settings
that the backend reads. The change adds placeholders and code defaults only.

### 1.1 Final audit supplement

The 2026-08-04 repository audit ran on `main` after commit `cd2ef88`. It
rechecked the source, dependencies, configuration, migrations, tests, model
evidence, runtime paths, and documentation. It removed only items confirmed as
unused or superseded. It also fixed confirmed replay and query defects.

The final-audit evidence is in
[FinalAuditAndHandoffReport.md](FinalAuditAndHandoffReport.md). This supplement
does not change the historical branch and test evidence above.

The current backend has 106 `Settings` fields. `backend/.env.example` contains
the same 106 keys with no missing or extra key. This supersedes the historical
107-key count below.

## 2. Validation Baseline

The Phase 2 validation reported:

- 217 backend tests passed.
- Alembic check passed.
- 13 frontend tests passed.
- TypeScript and Vite build passed.
- Root API status was `running`.
- Health status was `healthy`.
- Database health was `healthy`.
- Frontend returned HTTP 200.

These results prove the tested local paths.

They do not prove production readiness.

### 2.1 Documentation Parity Checks

Source-to-document checks reported:

| Check | Result |
| --- | --- |
| Backend Settings fields | 107 documented |
| Backend environment-example keys | Exact 107-key match |
| OpenAPI paths | All 15 documented |
| SQLAlchemy tables | All 20 documented |
| SQLAlchemy columns | All 379 represented |
| Required handover files | 26 present and non-empty |
| Relative Markdown links | All resolved |
| System architecture Mermaid diagrams | 6 present |
| Git whitespace check | Passed |

The following script help paths also executed successfully:

- `import_scada_csv.py`
- `build_scada_snapshots.py`
- `build_forecast_training_rows.py`
- `refresh_demand_forecast.py`
- `export_frozen_demand_model.py`
- `run_scada_batch.py`
- `run_live_scada_snapshot.py`

The backend test run emitted 7,584 repeated joblib warnings about a NumPy 2.5
array-shape deprecation. Tests still passed. The warning requires dependency or
artifact compatibility review.

## 3. Main Findings

### 3.1 Documentation was fragmented

The repository had:

- Multiple architecture files.
- Multiple API files.
- Multiple database files.
- A separate handover directory.
- Root runbooks.
- Long implementation plans.
- Empty placeholder documents.

There was no canonical index.

### 3.2 Some documents were empty

The following files contained zero lines at audit start:

- `docs/ApiContracts.md`
- `docs/Architecture.md`
- `docs/DashboardSpec.md`
- `docs/DatabaseSchema.md`
- `docs/PRD.md`
- `frontend/docs/ApiContracts.md`

These files must not be used as requirements.

### 3.3 Some documents were outdated

Examples:

- The old `docs/SystemArchitecture.md` listed only the mock grid provider.
- The old `docs/SystemArchitecture.md` omitted replay, batch, frozen model,
  capacity planning, and SCADA Test components.
- The old `docs/DatabaseDesign.md` listed only early database tables.
- The root README described PostgreSQL without clearly stating that local
  SQLite is the default and production PostgreSQL is not verified.
- Older flow diagrams contain earlier risk thresholds and recommendation text.
- `docs/LAUNCH_AND_DEPLOYMENT.md` describes Docker Compose as a practical
  target, but the repository has no Docker assets.

This phase replaced the root README, `docs/SystemArchitecture.md`, and
`docs/DatabaseDesign.md` with source-aligned documents.

### 3.4 One source context contains an unsupported model assumption

`docs/SCADA_OSI_CONTEXT.md` instructs maintainers to preserve an existing
XGBoost ensemble.

The repository has no XGBoost dependency or implementation.

The implemented candidates are:

- Ridge.
- HistGradientBoostingRegressor.
- RandomForestRegressor.
- ExtraTreesRegressor.
- Similar-period logic.
- Validated blends.

The new canonical model guide states this difference.

### 3.5 Authentication is not implemented

The database contains a `users` table.

The API contains no login, token, session, or role enforcement.

Several older high-level documents did not make this gap prominent.

The new canonical security, API, and component documents make it explicit.

### 3.6 OSI integration is not implemented

The historian provider is a disabled fail-closed boundary.

It has no transport.

No OSI endpoint or credential is defined.

The new OSI guide does not invent these values.

### 3.7 Local and production database state needed separation

The code defaults to SQLite.

PostgreSQL dependencies and connection options exist.

No production PostgreSQL instance or transfer procedure is verified.

The new database and deployment documents state this boundary.

### 3.8 The backend environment example was incomplete

`backend/.env.example` omitted 17 settings from
`backend/app/core/config.py`.

The missing groups included:

- Application identity and API prefix.
- Open-Meteo archive URL.
- National Hurricane Center settings.
- Weather retry backoff.
- Weighted weather policy.
- Training and simulated-live period boundaries.

The example now contains all 107 backend settings.

### 3.9 The API guide did not describe runtime failures

OpenAPI reports request validation automatically.

It does not infer all service errors.

The expanded API reference now records:

- Missing and expired capacity-plan contexts.
- Missing experiment source.
- Unsupported and oversize uploads.
- Incomplete replay dates.
- Missing complete replay periods.
- Provider and model failures.

### 3.10 Database field and control detail was incomplete

The earlier database guide listed tables and high-level purposes.

The expanded guide now records:

- Every model table.
- Every database field name.
- Actual foreign keys.
- Logical snapshot links that are not foreign keys.
- Unique constraints and indexes.
- Time-zone behavior.
- Backup, retention, archival, and audit gaps.

## 4. Existing Documentation Inventory

### 4.1 Root Documents

| File | Audit status | Action |
| --- | --- | --- |
| `README.md` | Outdated entry point | Replaced with canonical summary and index link |
| `CURRENT_STATUS.md` | Detailed current reference | Retain; review after each major release |
| `NEXT_TASKS.md` | Planning reference | Retain; not an operating contract |
| `RUNBOOK.md` | Detailed development runbook | Retain; canonical procedures now link from `docs/` |
| `AGENTS.md` | Agent working instructions | Retain; not user documentation |

### 4.2 Early Architecture and Contract Documents

| File | Audit status | Action |
| --- | --- | --- |
| `docs/SystemArchitecture.md` | Outdated | Replaced in this phase |
| `docs/Architecture.md` | Empty | Removed at `v1.0-handover-rc1` |
| `docs/BackendArchitecture.md` | Removed during final audit | Superseded by `SystemArchitecture.md` and `TechnicalComponentInventory.md` |
| `docs/FrontendArchitecture.md` | Removed during final audit | Superseded by `FrontendGuide.md` |
| `docs/APIContract.md` | Removed during final audit | Superseded by source-verified `APIReference.md` |
| `docs/ApiContracts.md` | Empty | Removed at `v1.0-handover-rc1` |
| `docs/DatabaseDesign.md` | Outdated | Replaced in this phase |
| `docs/DatabaseSchema.md` | Empty | Removed at `v1.0-handover-rc1` |
| `docs/DashboardSpec.md` | Empty | Removed at `v1.0-handover-rc1` |
| `docs/PRD.md` | Empty | Removed at `v1.0-handover-rc1` |

### 4.3 Flow and Decision Documents

| File | Audit status | Action |
| --- | --- | --- |
| `docs/ProgramFlowAndDecisionLogic.md` | Useful but long and partly historical | Retain as reference |
| `docs/SystemComponentFileMap.md` | Removed during final audit | Superseded by `TechnicalComponentInventory.md` |
| `docs/WGDSSComprehensiveTopDownFlowchart.md` | Useful visual history; older thresholds | Retain with caution |
| `docs/WGDSSComprehensiveTopDownFlowchart.svg` | Generated visual; older content | Retain with caution |
| `docs/WGDSSComprehensiveTopDownFlowchart.png` | Generated visual; older content | Retain with caution |
| `docs/WGDSSProgramFlowDiagram.md` | Useful summary; older scope | Retain with caution |
| `docs/WGDSSProgramFlowDiagram.svg` | Generated visual | Retain with caution |
| `docs/RecommendationEngine.md` | Removed during final audit | Superseded by `RiskAndSuggestionLogic.md` |
| `docs/RecommendationRules.md` | Removed during final audit | Superseded by `RiskAndSuggestionLogic.md` |

### 4.4 SCADA, Forecast, and Model Documents

| File | Audit status | Action |
| --- | --- | --- |
| `docs/SCADA_OSI_CONTEXT.md` | Authoritative context with unsupported XGBoost assumption | Retain; code wins on model implementation |
| `docs/SCADA_OSI_CONFIRMATION_REGISTER.md` | Current and useful | Retain |
| `docs/SCADA_OSI_READ_ONLY_SECURITY.md` | Current and useful | Retain |
| `docs/SCADA_WEATHER_MATH_UPGRADE_PLAN.md` | Large implementation history | Retain as plan and history |
| `docs/HISTORICAL_DATA_IMPORTS.md` | Useful extension guide | Retain |
| `docs/JUNE_SCADA_FORECAST_ASSESSMENT.md` | Useful validation report | Retain |
| `docs/ML_FORECAST_INTEGRITY_AUDIT.md` | Current audit evidence | Retain |
| `docs/FROZEN_MODEL_LIVE_DATA_AUDIT.md` | Current reference | Retain |
| `docs/FROZEN_MODEL_LIVE_DATA_IMPLEMENTATION_PLAN.md` | Implementation plan | Retain as history |
| `docs/FORECAST_DISPATCH_UPGRADE.md` | Earlier upgrade record | Retain as history |
| `docs/LIVE_SCADA_SNAPSHOT_EXPERIMENT.md` | Current experiment guide | Retain |
| `docs/LIVE_SCADA_SNAPSHOT_TEST_REPORT.md` | One test report | Retain as evidence, not a general contract |
| `docs/TECHNICAL_OVERVIEW_AND_ML.md` | Detailed and mostly current | Retain; canonical model guide is shorter |

### 4.5 Operations and External Services

| File | Audit status | Action |
| --- | --- | --- |
| `docs/OperationsGuide.md` | Detailed and useful | Retain as extended runbook |
| `docs/LAUNCH_AND_DEPLOYMENT.md` | Local launch is useful; production deployment is proposed | Use canonical installation and deployment guides |
| `docs/ExternalServices.md` | Useful provider reference | Retain; recheck terms before deployment |
| `docs/DEMO_REPLAY.md` | Current replay reference | Retain |
| `docs/PRESENT_TIME_NAVIGATION.md` | Current navigation reference | Retain |

### 4.6 Superseded Handover Directory

The audit originally recorded the 12-file `docs/handover/` set as material to
retain. That decision was reversed during release consolidation. The set was
compared with the canonical documents, current content was merged where
needed, and the set was removed at `v1.0-handover-rc1`.

Use [README.md](README.md) for the canonical document index. Do not recreate
the former handover directory. This note preserves the earlier retain decision
and its reversal.

### 4.7 Frontend-Local Documents

| File | Audit status | Action |
| --- | --- | --- |
| `frontend/README.md` | Empty | Removed at `v1.0-handover-rc1`. Use the root README and the canonical docs. |
| `frontend/docs/PROJECT_STATUS.md` | Outdated early status | Removed at `v1.0-handover-rc1`. Superseded by `CURRENT_STATUS.md`. |
| `frontend/docs/ApiContracts.md` | Empty | Removed at `v1.0-handover-rc1`. |

`frontend/docs/` is now empty and has been removed. The frontend is documented
by [FrontendGuide.md](FrontendGuide.md).

## 5. Duplicate Document Groups

This table records the duplication the audit found. Files marked `[removed]`
were deleted during the `v1.0-handover-rc1` release consolidation and no longer
exist. They are listed so the original finding stays readable.

| Topic | Duplicate files | Canonical file now |
| --- | --- | --- |
| API | `APIContract.md` `[removed]`, `ApiContracts.md` `[removed]`, `frontend/docs/ApiContracts.md` `[removed]` | [APIReference.md](APIReference.md) |
| Architecture | `Architecture.md` `[removed]`, `BackendArchitecture.md` `[removed]`, `FrontendArchitecture.md` `[removed]` | [SystemArchitecture.md](SystemArchitecture.md) |
| Database | `DatabaseDesign.md`, `DatabaseSchema.md` `[removed]` | [DatabaseDesign.md](DatabaseDesign.md) |
| Operations | `RUNBOOK.md`, `OperationsGuide.md` | [OperationsManual.md](OperationsManual.md) |
| Launch and deployment | `LAUNCH_AND_DEPLOYMENT.md` | [DeploymentAndRelease.md](DeploymentAndRelease.md) |
| Flow diagrams | `ProgramFlowAndDecisionLogic.md`, both WGDSS flowchart sets | [ProgramFlowAndDecisionLogic.md](ProgramFlowAndDecisionLogic.md) |
| Component map | `SystemComponentFileMap.md` `[removed]` | [TechnicalComponentInventory.md](TechnicalComponentInventory.md) |
| Product requirements | `PRD.md` `[removed]`, `DashboardSpec.md` `[removed]` | None. Both were empty placeholders. |

The `docs/README.md` index identifies the canonical file for each topic.

No legacy file was deleted during the audit phase itself. The later
`v1.0-handover-rc1` consolidation removed the superseded `docs/handover/` set,
the seven empty placeholder documents, and `frontend/docs/PROJECT_STATUS.md`.

## 6. Previously Undocumented or Under-Documented Code

This phase added canonical coverage for:

- Live SCADA upload endpoint.
- Excel workbook parsing.
- Holdout mode.
- Optional weighted weather in SCADA Test.
- Isolated experiment session storage.
- Frozen artifact security.
- Current risk and capacity plan separation.
- Batch SCADA provider.
- Historian fail-closed behavior.
- No-authentication status.
- Root-level and backend SQLite path risk.
- Frontend direct wind-provider call.
- CI scope and missing test types.
- Full configuration key groups.
- Every current backend environment setting.
- Every current API route and hidden legacy alias.
- Every current SQLAlchemy table and field.
- Procedure prerequisites, permissions, verification, failure response, and
  rollback.
- Symptom-based model, cache, alignment, and schema troubleshooting.

## 7. Code and Documentation Mismatches

| Mismatch | Source-code truth |
| --- | --- |
| Existing XGBoost ensemble | No XGBoost exists |
| PostgreSQL as current runtime | SQLite is the local default |
| Only mock grid provider exists | Batch provider exists; historian is disabled |
| Live SCADA is available | Only files, replay, batch, and experiment exist |
| Corrected spin equals TRA minus demand | Corrected spin is a separate imported tag |
| ML predicts TRA | ML predicts demand; risk holds current TRA or applies a plan |
| Heavy block capacities are available | Heavy block list is empty by default |
| Production deployment exists | Only local launcher and CI exist |
| User table provides authentication | No authentication flow exists |

## 8. New Canonical Documents

This phase created or replaced:

1. `README.md`
2. `docs/README.md`
3. `docs/SystemOverview.md`
4. `docs/SystemArchitecture.md`
5. `docs/TechnicalComponentInventory.md`
6. `docs/InstallationGuide.md`
7. `docs/ConfigurationReference.md`
8. `docs/APIReference.md`
9. `docs/DatabaseDesign.md`
10. `docs/DataDictionary.md`
11. `docs/SCADAIntegrationGuide.md`
12. `docs/OSIIntegrationGuide.md`
13. `docs/HistoricalDataAndMLGuide.md`
14. `docs/ForecastingAndMLDesign.md`
15. `docs/RiskAndSuggestionLogic.md`
16. `docs/GridOperationsLayer.md`
17. `docs/FrontendGuide.md`
18. `docs/OperationsManual.md`
19. `docs/TroubleshootingGuide.md`
20. `docs/TestingAndValidation.md`
21. `docs/SecurityGuide.md`
22. `docs/DeploymentAndRelease.md`
23. `docs/MaintenanceAndOwnership.md`
24. `docs/KnownRisksAndOpenDecisions.md`
25. `docs/HandoverChecklist.md`
26. `docs/RequirementsTraceabilityMatrix.md`
27. `docs/DocumentationAuditReport.md`

The root README is the repository entry point.

The `docs/README.md` file is the documentation index.

### 8.1 Phase 2 Expansion

This handover phase expanded:

- `docs/InstallationGuide.md`
- `docs/ConfigurationReference.md`
- `docs/APIReference.md`
- `docs/DatabaseDesign.md`
- `docs/DataDictionary.md`
- `docs/OperationsManual.md`
- `docs/TroubleshootingGuide.md`
- `docs/README.md`
- `docs/DocumentationAuditReport.md`

It also completed `backend/.env.example`.

### 8.2 SCADA and OSI Documentation Expansion

This handover phase expanded:

- `docs/SCADAIntegrationGuide.md`
- `docs/OSIIntegrationGuide.md`
- `docs/DataDictionary.md`
- `docs/SystemArchitecture.md`
- `docs/KnownRisksAndOpenDecisions.md`
- `docs/README.md`

The SCADA guide now compares eight possible read-only integration methods.

No method is selected or represented as implemented.

The OSI guide now covers:

- PI Data Archive.
- PI Asset Framework.
- PI Web API.
- PI SQL.
- Recorded, interpolated, and summary values.
- Digital states.
- Authentication and certificates.
- Firewall controls.
- Batching, pagination, and query limits.
- Failure recovery.
- Monitoring.
- The production mapping and enablement gates.

The architecture now contains six Mermaid diagrams.

The live integration diagram shows a one-way, read-only boundary.

No production code changed in this phase.

### 8.3 ML, Risk, and Suggestion Documentation Expansion

This handover phase expanded:

- `docs/HistoricalDataAndMLGuide.md`
- `docs/ForecastingAndMLDesign.md`
- `docs/RiskAndSuggestionLogic.md`
- `docs/DataDictionary.md`
- `docs/SystemArchitecture.md`
- `docs/KnownRisksAndOpenDecisions.md`
- `docs/README.md`

The source audit confirmed:

- The model uses direct +1h through +6h horizons.
- Model development uses a chronological 80/20 split.
- Candidate selection uses expanding walk-forward folds.
- The candidate must beat the selected baseline on MAE and RMSE.
- Runtime inference uses frozen preprocessing and estimators.
- The current model is not XGBoost.
- Risk uses a continuous normal-residual exceedance probability.
- Capacity planning is advisory and has no control path.

The audit also identified these gaps:

- WAPE is not calculated.
- Error by hour is not a formal release metric.
- Error by temperature band is not a formal release metric.
- A formal dataset version is not stored.
- Code and dependency versions are not stored in the artifact.
- Formal model approval, registry, drift monitoring, and automatic rollback do
  not exist.
- The requested two small units conflict with the current default of three
  unconfirmed small blocks.

No production code changed in this phase.

### 8.4 Grid Operations and Final Handover Review

This handover phase expanded:

- `docs/GridOperationsLayer.md`
- `docs/FrontendGuide.md`
- `docs/TestingAndValidation.md`
- `docs/SecurityGuide.md`
- `docs/DeploymentAndRelease.md`
- `docs/MaintenanceAndOwnership.md`
- `docs/KnownRisksAndOpenDecisions.md`
- `docs/HandoverChecklist.md`
- `docs/RequirementsTraceabilityMatrix.md`
- `docs/README.md`
- `docs/DocumentationAuditReport.md`

The source audit confirmed:

- Grid providers use one abstract contract.
- The batch SCADA provider returns aggregate evidence and no unit rows.
- Mock unit rows are demonstration data.
- Current TRA anchors capacity risk.
- Corrected System Spin remains a separate source quantity.
- The capacity-plan endpoint is advisory and stateless.
- The frontend has eight workspaces.
- The frontend keeps the last successful snapshot after a background refresh
  failure.
- The chart marks observed and forecast periods separately.
- The Live SCADA Test is isolated from model training and normal replay data.
- The API has no authentication or authorization.
- The historian boundary fails closed.
- No API route controls generation equipment.

The source audit also found:

- Planned outages are not implemented.
- Forced outages are not implemented.
- Maintenance restrictions are not implemented.
- Operator acknowledgement is not implemented.
- Operator override is not implemented.
- No complete operator decision ledger exists.
- Unit data is mock-only in the current main dashboard.
- `DashboardTimeContext.tsx` is not mounted by `main.tsx`.
- No automated browser, accessibility, visual, performance, security, or
  PostgreSQL integration suite exists.
- No production package, TLS configuration, secrets manager, or monitoring
  platform exists.
- The backend has no dependency lock.
- A transient untracked SQLite journal appeared during the initial audit and
  was absent after validation closed the database. Runtime artifacts still
  require review before packaging.

Validation on 2026-07-27 produced:

- 217 passing backend tests.
- 7,584 joblib and NumPy deprecation warnings from replay tests.
- 13 passing frontend tests in 5 files.
- A successful TypeScript and Vite production build.
- A clean Alembic check with no new upgrade operation.

No production code changed in this documentation phase.

## 9. Required Confirmations

The full register is in:

- [KnownRisksAndOpenDecisions.md](KnownRisksAndOpenDecisions.md)
- `docs/SCADA_OSI_CONFIRMATION_REGISTER.md`

The highest-priority confirmations are:

1. SCADA tag semantics and units.
2. OSI quality mapping.
3. Read-only production interface.
4. Reserve and risk policy.
5. Generation block roster.
6. Authentication and roles.
7. PostgreSQL and backup.
8. Production deployment and monitoring.
9. Model approval and retraining policy.
10. Named owners.
11. Approved unit roster and unit-status mapping.
12. Planned and forced outage sources.
13. Maintenance restrictions.
14. Operator acknowledgement and override workflow.
15. Security identity, TLS, secrets, and network design.
16. Forecast, risk, performance, accessibility, and operational acceptance
    limits.

## 10. Recommended Cleanup

Do not delete legacy documents during this phase.

After review:

1. Add a `Legacy` notice to each non-canonical file.
2. Move empty placeholders to `docs/legacy/`.
3. Add decision records for resolved conflicts.
4. Add a repeatable OpenAPI documentation generator.
5. Add a repeatable SQLAlchemy documentation generator.
6. Add a documentation link checker to CI.
7. Add Mermaid validation to CI.
8. Assign one owner to each canonical document.

## 11. Final Quality Review

The final review checked:

1. Canonical documents against current source files.
2. Versioned API paths.
3. Environment setting names.
4. Database and model terminology.
5. Grid provider behavior.
6. Frontend workspaces and states.
7. Test commands.
8. Deployment assets.
9. Read-only SCADA and OSI boundaries.
10. Training and inference separation.
11. Suggestion and execution separation.
12. Internal Markdown links.
13. Markdown tables and code fences.
14. Mermaid diagram blocks.
15. Credentials and sensitive placeholders.

The review did not:

- Approve production infrastructure.
- Validate a live SCADA or OSI connection.
- Approve SCADA semantics or units.
- Approve Grid Operations policy.
- Approve model performance.
- Complete a security assessment.
- Complete User Acceptance Testing.
- Complete operational acceptance.

### 11.1 Recommended next development tasks

1. Resolve the SCADA and OSI confirmation register.
2. Select and test one approved read-only source interface.
3. Add authentication and backend authorization.
4. Add PostgreSQL integration tests and backup or restore tests.
5. Add approved unit, outage, and maintenance data contracts.
6. Add stable reason codes and operator audit records.
7. Add a backend dependency lock and security scans.
8. Add end-to-end, accessibility, visual, and performance tests.
9. Add central monitoring and escalation.
10. Complete model, risk-policy, security, user, and operational approvals.

### 11.2 Recommended handover order

1. Repository and release identity.
2. Installation and configuration.
3. Architecture and component inventory.
4. API, database, and data dictionary.
5. SCADA and OSI read-only boundary.
6. Historical data and model lifecycle.
7. Forecast, risk, and suggestion behavior.
8. Grid Operations and frontend workflows.
9. Testing and validation.
10. Security and deployment.
11. Maintenance and ownership.
12. Known risks and open decisions.
13. Training and acceptance.
14. Final sign-off.

## 12. Audit Conclusion

The repository now has a canonical handover structure.

The new documents match the inspected source code.

Required legacy records remain for traceability. The final audit removed six
duplicate documents after references were redirected to the canonical files.

The index and audit report identify the canonical contract and record every
removed duplicate.

Unknown production values remain clearly marked.

No live SCADA, OSI transport, authentication, or generator-control capability
is claimed.
