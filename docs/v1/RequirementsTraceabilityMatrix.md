# Requirements Traceability Matrix

## 1. Status Terms

- Implemented.
- Partially implemented.
- Demonstration or mock.
- Proposed.
- Requires confirmation.

## 2. System Requirements

| ID | Requirement | Code evidence | Test evidence | Document | Status |
| --- | --- | --- | --- | --- | --- |
| SYS-001 | Provide one dashboard snapshot | `backend/app/api/dashboard.py`, `dashboard_service.py` | `test_dashboard_service.py` | [APIReference.md](APIReference.md) | Implemented |
| SYS-002 | Use a provider-based weather architecture | `weather_provider.py`, `weather_service.py` | `test_weather_service.py` | [SystemArchitecture.md](SystemArchitecture.md) | Implemented |
| SYS-003 | Use Open-Meteo as primary weather source | `open_meteo_provider.py` | `test_weather_service.py` | [ConfigurationReference.md](ConfigurationReference.md) | Implemented |
| SYS-004 | Support weather fallback | `weather_service.py`, `weatherapi_provider.py` | `test_weather_service.py` | [SystemOverview.md](SystemOverview.md) | Implemented |
| SYS-005 | Reconcile multiple forecast sources | `weather_service.py`, `met_norway_provider.py` | provider and weather tests | [ForecastingAndMLDesign.md](ForecastingAndMLDesign.md) | Implemented |
| SYS-006 | Use common weighted weather points | `temperature_sampling.py`, `temperature_aggregation_service.py` | `test_temperature_aggregation.py` | [DataDictionary.md](DataDictionary.md) | Implemented; requires confirmation |
| SYS-007 | Display an operational map | `WeatherMap.tsx` | No dedicated test | [FrontendGuide.md](FrontendGuide.md) | Implemented |
| SYS-008 | Display cloud and rainfall overlays | `WeatherMap.tsx` | No dedicated test | [FrontendGuide.md](FrontendGuide.md) | Implemented through external NASA services |
| SYS-009 | Display wind | `WindFlowLayer.tsx`, `windField.ts` | No dedicated test | [FrontendGuide.md](FrontendGuide.md) | Implemented |
| SYS-010 | Display storm tracking | `storm_tracking_service.py`, `WeatherMap.tsx` | Dashboard/API coverage only | [APIReference.md](APIReference.md) | Implemented |
| SYS-011 | Use a grid provider contract | `grid_provider.py`, `grid_provider_factory.py` | grid provider tests | [GridOperationsLayer.md](GridOperationsLayer.md) | Implemented |
| SYS-012 | Provide mock grid data | `mock_grid_provider.py` | `test_grid_service.py` | [GridOperationsLayer.md](GridOperationsLayer.md) | Demonstration or mock |
| SYS-013 | Import raw SCADA CSV data | `scada_import_service.py` | `test_scada_import_service.py` | [SCADAIntegrationGuide.md](SCADAIntegrationGuide.md) | Implemented |
| SYS-014 | Preserve source quality and provenance | `scada_data_contract.py`, `models/scada.py` | SCADA import tests | [DataDictionary.md](DataDictionary.md) | Implemented |
| SYS-015 | Prevent duplicate imports | `scada_import_service.py`, source hashes | SCADA import tests | [SCADAIntegrationGuide.md](SCADAIntegrationGuide.md) | Implemented |
| SYS-016 | Align irregular SCADA intervals by time | `scada_alignment_service.py` | `test_scada_alignment_service.py` | [DatabaseDesign.md](DatabaseDesign.md) | Implemented |
| SYS-017 | Build hourly grid snapshots | `scada_snapshot_service.py` | `test_scada_snapshot_service.py` | [DatabaseDesign.md](DatabaseDesign.md) | Implemented |
| SYS-018 | Replay historical SCADA data | `demo_replay_service.py`, replay API | replay tests | [OperationsManual.md](OperationsManual.md) | Implemented for historical use |
| SYS-019 | Process periodic SCADA files | `scada_batch_ingestion_service.py` | batch tests | [SCADAIntegrationGuide.md](SCADAIntegrationGuide.md) | Partially implemented |
| SYS-020 | Test an uploaded Excel snapshot | `excel_snapshot_scada_provider.py`, experiment API | experiment tests | [SCADAIntegrationGuide.md](SCADAIntegrationGuide.md) | Implemented experiment |
| SYS-021 | Keep experiment data separate | `live_scada_experiment_service.py` | experiment service tests | [SecurityGuide.md](SecurityGuide.md) | Implemented |
| SYS-022 | Build leakage-safe forecast features | `forecast_dataset_service.py`, `as_of_forecast_feature_service.py` | forecast feature tests | [ForecastingAndMLDesign.md](ForecastingAndMLDesign.md) | Implemented |
| SYS-023 | Exclude June from model training | `data_period_policy.py`, artifact service | frozen model and integrity tests | [HistoricalDataAndMLGuide.md](HistoricalDataAndMLGuide.md) | Implemented by configured policy |
| SYS-024 | Compare ML with baselines | `demand_forecast_model_service.py` | model tests | [ForecastingAndMLDesign.md](ForecastingAndMLDesign.md) | Implemented |
| SYS-025 | Use a chronological split | `demand_forecast_model_service.py` | model tests | [ForecastingAndMLDesign.md](ForecastingAndMLDesign.md) | Implemented |
| SYS-026 | Produce 1h through 6h forecasts | model and frozen inference services | frozen inference tests | [ForecastingAndMLDesign.md](ForecastingAndMLDesign.md) | Implemented |
| SYS-027 | Store forecast uncertainty | forecast result models and services | model tests | [DataDictionary.md](DataDictionary.md) | Implemented |
| SYS-028 | Use a frozen artifact at runtime | `frozen_snapshot_model_service.py` | frozen service tests | [HistoricalDataAndMLGuide.md](HistoricalDataAndMLGuide.md) | Implemented |
| SYS-029 | Calculate operating capacity risk | `risk_probability_engine.py` | `test_risk_probability_engine.py` | [RiskAndSuggestionLogic.md](RiskAndSuggestionLogic.md) | Implemented with prototype policy |
| SYS-030 | Anchor risk to current TRA | risk and capacity services | risk and capacity tests | [RiskAndSuggestionLogic.md](RiskAndSuggestionLogic.md) | Implemented |
| SYS-031 | Keep corrected spin separate | SCADA contract, dashboard service | dashboard and replay tests | [DataDictionary.md](DataDictionary.md) | Implemented |
| SYS-032 | Generate an advisory suggestion | `recommendation_engine.py` | recommendation tests | [RiskAndSuggestionLogic.md](RiskAndSuggestionLogic.md) | Implemented |
| SYS-033 | Evaluate hypothetical start blocks | `capacity_planning_service.py`, capacity API | capacity tests | [RiskAndSuggestionLogic.md](RiskAndSuggestionLogic.md) | Implemented with unconfirmed blocks |
| SYS-034 | Prevent automatic generator control | No write methods or command routes | Capacity API tests | [SecurityGuide.md](SecurityGuide.md) | Implemented boundary |
| SYS-035 | Support SQLite locally | database engine and configuration | Backend test suite | [DatabaseDesign.md](DatabaseDesign.md) | Implemented |
| SYS-036 | Support PostgreSQL | driver, SQLAlchemy, Alembic config | No PostgreSQL CI test | [DeploymentAndRelease.md](DeploymentAndRelease.md) | Partially implemented |
| SYS-037 | Manage schema migrations | `backend/alembic/` | CI Alembic upgrade and check | [DatabaseDesign.md](DatabaseDesign.md) | Implemented |
| SYS-038 | Provide structured logs | `logging_config.py`, request middleware | Health and API tests | [OperationsManual.md](OperationsManual.md) | Implemented locally |
| SYS-039 | Provide health status | health API | `test_health.py` | [APIReference.md](APIReference.md) | Implemented |
| SYS-040 | Protect API with authentication | No active code | No tests | [SecurityGuide.md](SecurityGuide.md) | Proposed |
| SYS-041 | Connect to an OSI historian | Disabled provider only | historian fail-closed test | [OSIIntegrationGuide.md](OSIIntegrationGuide.md) | Proposed |
| SYS-042 | Deploy as a production service | No deployment assets | CI build only | [DeploymentAndRelease.md](DeploymentAndRelease.md) | Proposed |
| SYS-043 | Show source freshness and quality | Dashboard data-quality and provenance fields | dashboard, replay, and provider tests | [FrontendGuide.md](FrontendGuide.md) | Partially implemented; limits require confirmation |
| SYS-044 | Show optional unit availability and running status | `GenerationUnitResponse`, Grid Operations workspace | grid and dashboard tests | [GridOperationsLayer.md](GridOperationsLayer.md) | Demonstration or mock |
| SYS-045 | Use planned outage restrictions | No code | No tests | [GridOperationsLayer.md](GridOperationsLayer.md) | Proposed |
| SYS-046 | Use forced outage restrictions | No code | No tests | [GridOperationsLayer.md](GridOperationsLayer.md) | Proposed |
| SYS-047 | Use maintenance restrictions | No code | No tests | [GridOperationsLayer.md](GridOperationsLayer.md) | Proposed |
| SYS-048 | Record operator acknowledgement | No code | No tests | [GridOperationsLayer.md](GridOperationsLayer.md) | Proposed |
| SYS-049 | Record operator override | No code | No tests | [GridOperationsLayer.md](GridOperationsLayer.md) | Proposed |
| SYS-050 | Record one operator decision audit history | Partial import, forecast, risk, and recommendation evidence | persistence and service tests | [GridOperationsLayer.md](GridOperationsLayer.md) | Partially implemented |
| SYS-051 | Use stable reason codes | Driver categories and free text | risk and capacity tests | [RiskAndSuggestionLogic.md](RiskAndSuggestionLogic.md) | Partially implemented |
| SYS-052 | Keep training separate from inference | frozen artifact and refresh services | frozen artifact and inference tests | [HistoricalDataAndMLGuide.md](HistoricalDataAndMLGuide.md) | Implemented |
| SYS-053 | Verify model integrity | optional artifact SHA-256 | frozen model tests | [SecurityGuide.md](SecurityGuide.md) | Partially implemented; production pin not required |
| SYS-054 | Verify dataset integrity | source hashes and raw preservation | SCADA and experiment tests | [SecurityGuide.md](SecurityGuide.md) | Partially implemented |
| SYS-055 | Protect application configuration | environment settings only | settings and service tests | [SecurityGuide.md](SecurityGuide.md) | Partially implemented |
| SYS-056 | Enforce SCADA and OSI read-only access | no command routes and fail-closed historian boundary | historian and capacity API tests | [SecurityGuide.md](SecurityGuide.md) | Implemented application boundary; production permission proof is proposed |
| SYS-057 | Provide role-based access control | No active code | No tests | [SecurityGuide.md](SecurityGuide.md) | Proposed |
| SYS-058 | Provide encrypted production traffic | No TLS configuration | No tests | [SecurityGuide.md](SecurityGuide.md) | Proposed |
| SYS-059 | Provide production backup and restore | No production implementation | No tests | [DeploymentAndRelease.md](DeploymentAndRelease.md) | Proposed |
| SYS-060 | Provide controlled application rollback | Documented procedure only | No production exercise | [DeploymentAndRelease.md](DeploymentAndRelease.md) | Proposed |
| SYS-061 | Provide controlled model rollback | Prior artifact can be selected manually | frozen artifact tests only | [DeploymentAndRelease.md](DeploymentAndRelease.md) | Partially implemented |
| SYS-062 | Provide central monitoring and escalation | Local logs and provider state only | health and provider tests | [MaintenanceAndOwnership.md](MaintenanceAndOwnership.md) | Partially implemented |
| SYS-063 | Provide accessible operator interface | Native controls and text states | component tests only | [FrontendGuide.md](FrontendGuide.md) | Partially implemented; audit required |
| SYS-064 | Support control-room responsive layouts | responsive CSS and internal overflow | component tests only | [FrontendGuide.md](FrontendGuide.md) | Partially implemented; visual acceptance required |
| SYS-065 | Provide unit commitment support | No code | No tests | [GridOperationsLayer.md](GridOperationsLayer.md) | Proposed |
| SYS-066 | Provide dispatch planning support | No code | No tests | [GridOperationsLayer.md](GridOperationsLayer.md) | Proposed |
| SYS-067 | Provide post-event review | Replay evidence exists; no workflow | replay tests | [GridOperationsLayer.md](GridOperationsLayer.md) | Partially implemented |

## 3. Documentation Handover Requirements

| ID | Requirement | Evidence | Status |
| --- | --- | --- | --- |
| DOC-001 | Explain the system | `SystemOverview.md` | Complete for this phase |
| DOC-002 | Explain architecture | `SystemArchitecture.md` | Complete for this phase |
| DOC-003 | Inventory technical components | `TechnicalComponentInventory.md` | Complete for this phase |
| DOC-004 | Explain installation | `InstallationGuide.md` | Complete for local use |
| DOC-005 | Explain configuration | `ConfigurationReference.md` | Complete for current settings |
| DOC-006 | Explain API | `APIReference.md` | Complete for current routes |
| DOC-007 | Explain database | `DatabaseDesign.md` | Complete for current models |
| DOC-008 | Define fields | `DataDictionary.md` | Complete for current main contracts |
| DOC-009 | Explain SCADA import | `SCADAIntegrationGuide.md` | Complete for file paths |
| DOC-010 | Explain OSI path | `OSIIntegrationGuide.md` | Complete as proposed boundary |
| DOC-011 | Explain ML maintenance | `HistoricalDataAndMLGuide.md` | Complete for supervised local workflow |
| DOC-012 | Explain forecast design | `ForecastingAndMLDesign.md` | Complete for current implementation |
| DOC-013 | Explain risk and suggestions | `RiskAndSuggestionLogic.md` | Complete with unconfirmed values labelled |
| DOC-014 | Explain Grid Operations | `GridOperationsLayer.md` | Complete for current providers and proposed operational records |
| DOC-015 | Explain frontend | `FrontendGuide.md` | Complete for current pages, components, states, map, and operator interactions |
| DOC-016 | Explain operation | `OperationsManual.md` | Complete for local and replay operation |
| DOC-017 | Explain troubleshooting | `TroubleshootingGuide.md` | Initial complete guide |
| DOC-018 | Explain tests | `TestingAndValidation.md` | Complete for current suites, acceptance criteria, and test traceability |
| DOC-019 | Explain security | `SecurityGuide.md` | Complete for current controls, missing production controls, and approvals |
| DOC-020 | Explain deployment | `DeploymentAndRelease.md` | Complete for local release; production remains proposed |
| DOC-021 | Define maintenance | `MaintenanceAndOwnership.md` | Complete proposed component ownership and maintenance model |
| DOC-022 | Record open decisions | `KnownRisksAndOpenDecisions.md` | Complete current decision register |
| DOC-023 | Provide checklist | `HandoverChecklist.md` | Complete transfer, security, operations, training, and acceptance checklist |
| DOC-024 | Audit documentation | `DocumentationAuditReport.md` | Complete through Goal 5 |

## 4. Operational Handover Requirements

| ID | Requirement | Evidence | Status |
| --- | --- | --- | --- |
| HND-001 | Repository access and release identity | [HandoverChecklist.md](HandoverChecklist.md), sections 2 through 4 | Requires completion |
| HND-002 | Repeatable build and validation | [InstallationGuide.md](InstallationGuide.md), [TestingAndValidation.md](TestingAndValidation.md) | Implemented locally |
| HND-003 | Secure credential transfer | [SecurityGuide.md](SecurityGuide.md), [HandoverChecklist.md](HandoverChecklist.md) | Proposed |
| HND-004 | Database access and recovery | [DatabaseDesign.md](DatabaseDesign.md), [OperationsManual.md](OperationsManual.md) | Local access implemented; production recovery proposed |
| HND-005 | SCADA and OSI read-only evidence | [SCADAIntegrationGuide.md](SCADAIntegrationGuide.md), [OSIIntegrationGuide.md](OSIIntegrationGuide.md) | File paths implemented; live interface proposed |
| HND-006 | Approved model and training evidence | [HistoricalDataAndMLGuide.md](HistoricalDataAndMLGuide.md) | Technical package implemented; formal approval proposed |
| HND-007 | Grid Operations approval | [GridOperationsLayer.md](GridOperationsLayer.md) | Requires confirmation |
| HND-008 | Security approval | [SecurityGuide.md](SecurityGuide.md) | Proposed |
| HND-009 | User and operational acceptance | [TestingAndValidation.md](TestingAndValidation.md) | Proposed |
| HND-010 | Named maintenance owners | [MaintenanceAndOwnership.md](MaintenanceAndOwnership.md) | Requires confirmation |
| HND-011 | Final sign-off | [HandoverChecklist.md](HandoverChecklist.md), section 27 | Requires completion |
