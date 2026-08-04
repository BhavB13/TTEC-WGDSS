# WGDSS Technical Handover Documentation

## Purpose

This directory contains the canonical technical handover package for the
T&TEC Weather-Based Generation Decision Support System (WGDSS).

The source code is the primary source of truth. Tag `v1.0-handover-rc1`
records the 2026-08-03 baseline at code-freeze commit `bf488dc`. The current
handoff candidate includes the 2026-08-04 final audit changes documented in
`FinalAuditAndHandoffReport.md`. Create a new reviewed tag before transfer.

## This Is An Unfinished Program

WGDSS is handed over as an **integration-ready prototype**, not as a finished
product. Live SCADA integration, AspenTech OSI historian integration,
authentication, TLS, secrets management, production hosting, monitoring, and
backup are **NOT IMPLEMENTED**.

Read [NotImplementedRegister.md](NotImplementedRegister.md) first. It is the
single authoritative list of what does not exist, what must be built, and which
role owns each item.

Read [ReleaseRecord-v1.0-handover-rc1.md](ReleaseRecord-v1.0-handover-rc1.md)
for the validation evidence behind this release and its known limitations.

These documents use Simplified Technical English principles. They do not claim
formal ASD-STE100 certification.

## Status Terms

Use these terms consistently:

| Term | Meaning |
| --- | --- |
| Implemented | The source code contains the function and tests cover the main path. |
| Partially implemented | The source code contains part of the function. A required production element is missing. |
| Demonstration or mock | The function supports demonstrations, replay, or tests. It is not a production data source. |
| Proposed | The repository contains a plan or interface only. |
| Requires confirmation | T&TEC or AspenTech OSI information is required. |

## Recommended Reading Order

0. [NotImplementedRegister.md](NotImplementedRegister.md) — read this first
1. [SystemOverview.md](SystemOverview.md)
2. [SystemArchitecture.md](SystemArchitecture.md)
3. [TechnicalComponentInventory.md](TechnicalComponentInventory.md)
4. [InstallationGuide.md](InstallationGuide.md)
5. [ConfigurationReference.md](ConfigurationReference.md)
6. [OperationsManual.md](OperationsManual.md)
7. [SCADAIntegrationGuide.md](SCADAIntegrationGuide.md)
8. [OSIIntegrationGuide.md](OSIIntegrationGuide.md)
9. [ForecastingAndMLDesign.md](ForecastingAndMLDesign.md)
10. [RiskAndSuggestionLogic.md](RiskAndSuggestionLogic.md)
11. [GridOperationsLayer.md](GridOperationsLayer.md)
12. [FrontendGuide.md](FrontendGuide.md)
13. [TestingAndValidation.md](TestingAndValidation.md)
14. [SecurityGuide.md](SecurityGuide.md)
15. [DeploymentAndRelease.md](DeploymentAndRelease.md)
16. [MaintenanceAndOwnership.md](MaintenanceAndOwnership.md)
17. [KnownRisksAndOpenDecisions.md](KnownRisksAndOpenDecisions.md)
18. [RequirementsTraceabilityMatrix.md](RequirementsTraceabilityMatrix.md)
19. [HandoverChecklist.md](HandoverChecklist.md)
20. [MODEL_ARTIFACT_STATUS.md](MODEL_ARTIFACT_STATUS.md)
21. [ReleaseRecord-v1.0-handover-rc1.md](ReleaseRecord-v1.0-handover-rc1.md)
22. [FinalAuditAndHandoffReport.md](FinalAuditAndHandoffReport.md)
22. [FinalAuditAndHandoffReport.md](FinalAuditAndHandoffReport.md)

## Canonical Document Set

| Document | Purpose |
| --- | --- |
| [NotImplementedRegister.md](NotImplementedRegister.md) | **Authoritative list of every function that is NOT IMPLEMENTED, with an owner slot for each** |
| [ReleaseRecord-v1.0-handover-rc1.md](ReleaseRecord-v1.0-handover-rc1.md) | Validation evidence, warnings, and limitations for the tagged release |
| [SystemOverview.md](SystemOverview.md) | Scope, users, data modes, and operational boundary |
| [SystemArchitecture.md](SystemArchitecture.md) | Runtime layers, components, and Mermaid diagrams |
| [TechnicalComponentInventory.md](TechnicalComponentInventory.md) | Component locations, contracts, dependencies, tests, and status |
| [InstallationGuide.md](InstallationGuide.md) | Verified platforms, installation, migrations, startup, build, shutdown, and failures |
| [ConfigurationReference.md](ConfigurationReference.md) | Every backend and frontend environment setting, default, reader, sensitivity, restart rule, and failure behavior |
| [APIReference.md](APIReference.md) | Every current HTTP route, schema, status code, dependency, cache, legacy alias, and experiment boundary |
| [DatabaseDesign.md](DatabaseDesign.md) | Every SQLAlchemy table, field group, relationship, constraint, index, migration, and database control gap |
| [DataDictionary.md](DataDictionary.md) | Canonical SCADA, weather, grid, forecast, quality, risk, and recommendation field handling |
| [SCADAIntegrationGuide.md](SCADAIntegrationGuide.md) | Implemented file paths, candidate read-only interfaces, canonical staging, quality, monitoring, tests, and rollback |
| [OSIIntegrationGuide.md](OSIIntegrationGuide.md) | Version-neutral PI architecture, value modes, security boundary, mapping, recovery, and enablement gate |
| [HistoricalDataAndMLGuide.md](HistoricalDataAndMLGuide.md) | Separate data, training, evaluation, approval, deployment, inference, monitoring, and rollback workflows |
| [ForecastingAndMLDesign.md](ForecastingAndMLDesign.md) | Current feature contract, candidates, baselines, validation, uncertainty, leakage controls, and design gaps |
| [RiskAndSuggestionLogic.md](RiskAndSuggestionLogic.md) | Continuous generation-need probability, advisory capacity planning, operator boundary, and required confirmations |
| [GridOperationsLayer.md](GridOperationsLayer.md) | Provider contracts, aggregate grid evidence, advisory stages, future outage and operator records, and operational confirmations |
| [FrontendGuide.md](FrontendGuide.md) | React workspaces, components, API use, states, charts, map, accessibility, responsive behavior, and operator interactions |
| [OperationsManual.md](OperationsManual.md) | Start, stop, checks, data workflows, backup, restore, rollback, failure, and escalation procedures |
| [TroubleshootingGuide.md](TroubleshootingGuide.md) | Symptom-based fault isolation for runtime, database, provider, SCADA, model, API, cache, and map failures |
| [TestingAndValidation.md](TestingAndValidation.md) | Test suites, acceptance criteria, test traceability, continuous integration, and production test gaps |
| [SecurityGuide.md](SecurityGuide.md) | Current controls, production security design requirements, integrity controls, and required approvals |
| [DeploymentAndRelease.md](DeploymentAndRelease.md) | Local release process, proposed production topology, approvals, migrations, model release, and rollback |
| [MaintenanceAndOwnership.md](MaintenanceAndOwnership.md) | Proposed component ownership, maintenance schedules, monitoring, escalation, and change records |
| [KnownRisksAndOpenDecisions.md](KnownRisksAndOpenDecisions.md) | Confirmations, limitations, and blockers |
| [HandoverChecklist.md](HandoverChecklist.md) | Transfer and acceptance checklist |
| [RequirementsTraceabilityMatrix.md](RequirementsTraceabilityMatrix.md) | Requirement-to-code and test mapping |
| [DocumentationAuditReport.md](DocumentationAuditReport.md) | Documentation inventory and findings |
| [CodeReviewFindingsAndFixes.md](CodeReviewFindingsAndFixes.md) | Source-review defects, applied fixes, and verification |
| [MODEL_ARTIFACT_STATUS.md](MODEL_ARTIFACT_STATUS.md) | Reviewed frozen artifact manifest, hash, technical state, evidence, and approval limits |
| [FinalAuditAndHandoffReport.md](FinalAuditAndHandoffReport.md) | Final cleanup scope, validation evidence, security findings, limitations, and required confirmations |
| [FinalAuditAndHandoffReport.md](FinalAuditAndHandoffReport.md) | Final cleanup scope, reproducibility checks, defects, validation results, and remaining handoff gates |

## Existing Reference Material

The repository contains earlier design notes and detailed analysis. These files
remain useful for traceability. They are not the canonical entry point.

Important reference files include:

- `CURRENT_STATUS.md`
- `RUNBOOK.md`
- `docs/SCADA_OSI_CONTEXT.md`
- `docs/SCADA_OSI_CONFIRMATION_REGISTER.md`
- `docs/SCADA_OSI_READ_ONLY_SECURITY.md`
- `docs/SCADA_WEATHER_MATH_UPGRADE_PLAN.md`
- `docs/DEMO_REPLAY.md`
- `docs/LIVE_SCADA_SNAPSHOT_EXPERIMENT.md`
- `docs/ML_FORECAST_INTEGRITY_AUDIT.md`

See [DocumentationAuditReport.md](DocumentationAuditReport.md) before using an
older file as an implementation contract.

## Source Verification

The handover documents use these generated source views:

- FastAPI OpenAPI route and Pydantic schema metadata.
- SQLAlchemy table, column, relationship, constraint, and index metadata.
- Pydantic Settings field metadata.
- Alembic migration state.
- Package manifests and lock files.
- Local launcher and continuous integration commands.

When source and documentation differ, use source as the immediate truth and
open a documentation correction.

## Current Documentation Validation

On 2026-07-27:

- All 107 backend settings matched `backend/.env.example`.
- All 15 OpenAPI paths were documented.
- All 20 SQLAlchemy tables and 379 columns were represented.
- All relative Markdown links resolved.
- 217 backend tests passed.
- The backend reported 7,584 joblib and NumPy deprecation warnings.
- Alembic reported no new upgrade operations.
- 13 frontend tests passed.
- The TypeScript and Vite build passed.

On 2026-07-29, after the source-code review recorded in
[CodeReviewFindingsAndFixes.md](CodeReviewFindingsAndFixes.md):

- 227 backend tests passed.
- Alembic reported no new upgrade operations.
- 13 frontend tests passed.
- The TypeScript and Vite build passed.
- The `DEBUG` setting was removed from the backend and from
  `backend/.env.example`, so the 2026-07-27 settings count is superseded.
- `frontend/src/context/DashboardTimeContext.tsx` was removed.

On 2026-08-03, for tag `v1.0-handover-rc1` at commit `bf488dc`:

- 247 backend tests passed, 0 failed, 0 skipped.
- The backend reported 1,812 joblib and NumPy deprecation warnings.
- Alembic applied 22 migrations to a clean database and reported no new upgrade
  operations. Head is `4e1f2a3b5c84`.
- 13 frontend tests passed in 5 files.
- The TypeScript and Vite build passed.
- The frozen model artifact SHA-256 matched its configured pin.
- FastAPI started, `/api/v1/health` returned HTTP 200, and
  `/api/v1/dashboard/snapshot` returned HTTP 200 with all six direct horizons
  and the correct advisory and provenance labels.
- All seven workspaces were checked at 1366 x 768 with no document scroll and
  no browser console errors.
- Two defects found during this validation were fixed and are recorded in
  [ReleaseRecord-v1.0-handover-rc1.md](ReleaseRecord-v1.0-handover-rc1.md)
  section 5.

Full evidence, warnings, and limitations:
[ReleaseRecord-v1.0-handover-rc1.md](ReleaseRecord-v1.0-handover-rc1.md).

On 2026-08-04, for the untagged final-audit candidate after `cd2ef88`:

- A clean Python 3.12 environment installed all pinned dependencies.
- 247 backend tests passed.
- Ruff and pip-audit passed.
- All 22 migrations applied to a blank SQLite database and Alembic reported
  no schema drift.
- npm installed from the lockfile and reported zero known vulnerabilities.
- Strict TypeScript checks, 13 frontend tests, and the production build passed.
- The frozen model integrity audit and configured SHA-256 check passed.
- Clean backend and frontend processes returned HTTP 200 during smoke tests.

See [FinalAuditAndHandoffReport.md](FinalAuditAndHandoffReport.md) for the
cleanup decisions, measured latency, security gaps, and external approval
requirements. Create a reviewed commit and tag before transfer.

See [DocumentationAuditReport.md](DocumentationAuditReport.md) for limits and
warnings.

## Required Confirmations

The following values are not confirmed:

1. Production SCADA and OSI interface.
2. SCADA tag semantics and engineering units.
3. OSI quality-code mapping.
4. Approved reserve target and probability bands.
5. Approved generation block capacities and start times.
6. Production identity provider and roles.
7. Production database, network, TLS, secrets, and backup design.
8. Production service levels and recovery targets.
9. Model approval thresholds and retraining authority.
10. Data ownership, retention, and disposal rules.
11. Approved read-only SCADA or historian interface.
12. PI or AVEVA product, version, point model, and query limits.
13. Service identity, certificates, firewall path, and network zones.
14. Source timestamp, quality, revision, and backfill semantics.

Do not replace these items with inferred values.

## Final Handover Use

Use these files to close the transfer:

1. [NotImplementedRegister.md](NotImplementedRegister.md)
2. [ReleaseRecord-v1.0-handover-rc1.md](ReleaseRecord-v1.0-handover-rc1.md)
3. [KnownRisksAndOpenDecisions.md](KnownRisksAndOpenDecisions.md)
4. [RequirementsTraceabilityMatrix.md](RequirementsTraceabilityMatrix.md)
5. [HandoverChecklist.md](HandoverChecklist.md)
6. [DocumentationAuditReport.md](DocumentationAuditReport.md)
7. [CodeReviewFindingsAndFixes.md](CodeReviewFindingsAndFixes.md)
8. [FinalAuditAndHandoffReport.md](FinalAuditAndHandoffReport.md)

Tag `v1.0-handover-rc1` remains the previous release-candidate baseline. The
2026-08-04 cleanup and verification evidence is recorded in
[FinalAuditAndHandoffReport.md](FinalAuditAndHandoffReport.md). Create a new
tag only after review and commit of that candidate state.

Local runtime artifacts remain on the development machine and are Git-ignored:
SQLite databases, logs, experiment session directories, the frontend build
output, and the frozen model artifact. Exclude all of them from a handover
archive, except the model artifact, which must be transferred separately
through an approved path and re-hashed on arrival.

The repository owner must inspect and classify these items before creating a
handover tag or package.
