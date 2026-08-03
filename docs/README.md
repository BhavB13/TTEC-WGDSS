# WGDSS Technical Handover Documentation

## Purpose

This directory contains the canonical technical handover package for the
T&TEC Weather-Based Generation Decision Support System (WGDSS).

The source code is the primary source of truth. These documents describe the
repository state on the `experiment/live-scada-snapshot` branch on
2026-07-27.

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

## Canonical Document Set

| Document | Purpose |
| --- | --- |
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
- `docs/handover/`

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

1. [KnownRisksAndOpenDecisions.md](KnownRisksAndOpenDecisions.md)
2. [RequirementsTraceabilityMatrix.md](RequirementsTraceabilityMatrix.md)
3. [HandoverChecklist.md](HandoverChecklist.md)
4. [DocumentationAuditReport.md](DocumentationAuditReport.md)
5. [CodeReviewFindingsAndFixes.md](CodeReviewFindingsAndFixes.md)

The current worktree contains uncommitted application work.

A transient SQLite journal appeared during the initial audit and was absent
after validation closed the database.

The repository owner must inspect and classify these items before creating a
handover tag or package.
