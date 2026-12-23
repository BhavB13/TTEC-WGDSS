# WGDSS General Handover Package

## Purpose

This document defines the information that should accompany a technical
handover of the T&TEC Weather Grid Decision Support System (WGDSS).

The handover package must allow the receiving team to understand, install,
configure, operate, maintain, test, troubleshoot, and continue development of
the system.

WGDSS is an advisory decision-support system. It does not automatically control
generation equipment. SCADA and historian integrations must remain read-only.

## 1. Core System Documents

Include:

1. `README.md`
2. `docs/SystemOverview.md`
3. `docs/SystemArchitecture.md`
4. `docs/TechnicalComponentInventory.md`
5. `docs/DataDictionary.md`

These documents should describe the system purpose, boundaries, architecture,
components, data fields, units, sources, dependencies, and implementation
status.

## 2. Installation and Operation

Include:

1. `docs/InstallationGuide.md`
2. `docs/ConfigurationReference.md`
3. `docs/OperationsManual.md`
4. `docs/TroubleshootingGuide.md`
5. `docs/DeploymentAndRelease.md`
6. `RUNBOOK.md`

These documents must contain verified installation, startup, shutdown,
health-check, backup, restore, deployment, and rollback procedures.

Do not include real passwords, tokens, API keys, certificates, or operational
credentials.

## 3. Interfaces and Data

Include:

1. `docs/APIReference.md`
2. `docs/DatabaseDesign.md`
3. `docs/SCADAIntegrationGuide.md`
4. `docs/OSIIntegrationGuide.md`
5. Sanitized sample SCADA records
6. Sanitized example weather responses
7. Input schemas and import-validation examples

The SCADA and OSI documents must identify all tags, units, quality values,
sampling rules, servers, and connection details that still require T&TEC
confirmation.

## 4. Forecasting and Decision Logic

Include:

1. `docs/HistoricalDataAndMLGuide.md`
2. `docs/ForecastingAndMLDesign.md`
3. `docs/RiskAndSuggestionLogic.md`
4. `docs/GridOperationsLayer.md`
5. `docs/ML_FORECAST_INTEGRITY_AUDIT.md`

The approved model release package should include:

1. Trained model artifact
2. SHA-256 artifact hash
3. Model and dataset versions
4. Exact feature order
5. Fitted preprocessing and fill values
6. Training and validation periods
7. Forecast-horizon metrics
8. Baseline comparisons
9. Forecast uncertainty
10. Known limitations
11. Previous approved rollback artifact

A model artifact without its preprocessing, feature contract, hash, and
validation evidence is not a complete model handover.

## 5. Quality, Security, and Governance

Include:

1. `docs/TestingAndValidation.md`
2. `docs/SecurityGuide.md`
3. `docs/MaintenanceAndOwnership.md`
4. `docs/KnownRisksAndOpenDecisions.md`
5. `docs/RequirementsTraceabilityMatrix.md`
6. `docs/DocumentationAuditReport.md`
7. `docs/HandoverChecklist.md`

Also include release-candidate test results for the backend, frontend, API,
database, data ingestion, historical replay, forecasting, and data-quality
checks.

## 6. Administrative Information

Record:

1. Repository URL
2. Release branch
3. Release commit SHA
4. Release tag
5. Dependency and license inventory
6. Environment ownership
7. Component ownership
8. Support and escalation contacts
9. Database backup and restore evidence
10. Security review status
11. Operational acceptance status
12. Known issues
13. Post-handover support period

Transfer credentials through an approved secure channel. Do not store
credentials in the repository or handover archive.

## 7. Required Confirmations

The receiving team and T&TEC should confirm:

1. SCADA demand tag and unit
2. Total Available definition and tag
3. Total Running Availability definition and tag
4. Spin and corrected-spin definitions
5. Timestamp and time-zone policy
6. Accepted SCADA quality values
7. Data freshness limits
8. Reserve policy and thresholds
9. Generator capacities and startup times
10. OSI or historian access method
11. Authentication and network requirements
12. Approved model artifact
13. Production database and deployment architecture
14. Application and infrastructure owners

## 8. Archive Exclusions

Exclude these items from a general source handover archive unless the receiving
team explicitly requires them:

- `.git`
- Python virtual environments
- `frontend/node_modules`
- frontend build output
- caches and temporary files
- local log files
- `.env` and `.env.local` files
- credentials and certificates
- local runtime databases
- uploaded or generated runtime-session data

Use the documented database backup procedure when production data must be
transferred. Do not treat a local development database as a production backup.

## 9. Final Acceptance

Before handover, verify:

1. The release commit and tag exist.
2. The documented build commands succeed.
3. The backend and frontend start successfully.
4. Database migrations are current.
5. Required model artifacts pass hash verification.
6. Tests and smoke checks pass.
7. Backup and restore procedures are tested.
8. No credentials exist in the archive.
9. Open decisions have assigned owners.
10. The receiving team signs the handover checklist.
