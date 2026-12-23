# Maintenance and Ownership

## 1. Purpose

This document defines proposed maintenance responsibilities.

T&TEC must assign named people and teams.

No placeholder is an approved owner.

## 2. Ownership Principles

Each component must have:

- One accountable owner.
- A supporting owner.
- A support contact.
- An escalation contact.
- A review interval.
- An approved change process.

Separate:

- Application ownership.
- Data ownership.
- Model ownership.
- Risk-policy ownership.
- Operational decision authority.
- Security authority.

## 3. Proposed Component Ownership

| Component | Accountable owner | Supporting owner | Current status |
| --- | --- | --- | --- |
| Product scope | `<PRODUCT_OWNER>` | `<CONTROL_ENGINEERING_OWNER>` | Requires confirmation |
| Operator workflow | `<CONTROL_ROOM_PROCESS_OWNER>` | `<GENERATION_OPERATIONS_OWNER>` | Requires confirmation |
| Frontend | `<FRONTEND_APPLICATION_OWNER>` | `<CONTROL_ROOM_UAT_OWNER>` | Requires confirmation |
| Backend API | `<BACKEND_APPLICATION_OWNER>` | `<PLATFORM_OWNER>` | Requires confirmation |
| Weather providers | `<WEATHER_DATA_OWNER>` | `<BACKEND_APPLICATION_OWNER>` | Requires confirmation |
| Weather weighting policy | `<LOAD_RESEARCH_OWNER>` | `<CONTROL_ENGINEERING_OWNER>` | Requires confirmation |
| Map and external imagery | `<FRONTEND_APPLICATION_OWNER>` | `<VENDOR_MANAGEMENT_OWNER>` | Requires confirmation |
| SCADA file import | `<SCADA_DATA_OWNER>` | `<OT_OSI_INTEGRATION_OWNER>` | Requires confirmation |
| Future OSI adapter | `<OT_OSI_INTEGRATION_OWNER>` | `<CYBERSECURITY_OWNER>` | Proposed |
| SCADA tag semantics | `<SCADA_SEMANTIC_OWNER>` | `<CONTROL_ENGINEERING_OWNER>` | Requires confirmation |
| Database | `<DATABASE_OWNER>` | `<PLATFORM_OWNER>` | Requires confirmation |
| Forecast dataset | `<DATA_GOVERNANCE_OWNER>` | `<MODEL_OWNER>` | Requires confirmation |
| Forecast model | `<MODEL_OWNER>` | `<MODEL_RISK_OWNER>` | Requires confirmation |
| Model approval | `<MODEL_APPROVER>` | `<CONTROL_ENGINEERING_OWNER>` | Proposed |
| Capacity-risk policy | `<CONTROL_ENGINEERING_POLICY_OWNER>` | `<MODEL_RISK_OWNER>` | Requires confirmation |
| Generation block roster | `<GENERATION_OPERATIONS_OWNER>` | `<CONTROL_ENGINEERING_OWNER>` | Requires confirmation |
| Authentication and roles | `<IDENTITY_OWNER>` | `<CYBERSECURITY_OWNER>` | Proposed |
| Security | `<CYBERSECURITY_OWNER>` | `<PLATFORM_OWNER>` | Requires confirmation |
| Deployment | `<RELEASE_OWNER>` | `<BACKEND_APPLICATION_OWNER>` | Requires confirmation |
| CI and test automation | `<TEST_AUTOMATION_OWNER>` | `<PLATFORM_OWNER>` | Requires confirmation |
| Operations monitoring | `<SERVICE_OPERATIONS_OWNER>` | `<APPLICATION_OWNER>` | Proposed |
| Documentation | Component owner | `<DOCUMENTATION_OWNER>` | Requires confirmation |

## 4. Operational Authority

WGDSS creates advisory outputs.

The operator reviews those outputs.

An approved T&TEC procedure governs execution.

The application owner does not become the generation-dispatch authority.

The model owner does not become the generation-dispatch authority.

## 5. Maintenance Schedule

### 5.1 Each use or shift

Check:

- API health.
- Data mode.
- Source provider.
- Observation time.
- Source age.
- Stale warnings.
- Missing fields.
- Model version.
- Risk-policy status.
- Advisory-only label.

Record an incident when a required source is unavailable.

### 5.2 Daily

Review:

- API errors.
- Provider failures.
- Grid-source age.
- Forecast freshness.
- Model artifact state.
- Batch inbox when used.
- Disk capacity.
- Failed imports.

Daily review is proposed.

The service owner must approve the schedule.

### 5.3 Weekly

Review:

- Repeated provider failures.
- Application exceptions.
- Experiment-session growth.
- Batch watermarks.
- Missing and degraded data.
- Certificate-expiry status when certificates exist.
- Open incidents.

### 5.4 Monthly

Review:

- Dependencies.
- Vulnerabilities.
- Weather-provider terms and quotas.
- Database growth.
- Backup result.
- Restore-test schedule.
- Forecast error.
- Prediction interval coverage.
- Quality-code distribution.
- Stale-data incidents.
- Open decisions.
- Documentation changes.

### 5.5 Quarterly

Proposed review:

- Access rights.
- Service accounts.
- Firewall rules.
- Certificate process.
- Data retention.
- Model drift.
- Baseline comparison.
- Risk calibration.
- Operator feedback.
- Disaster recovery.
- Documentation ownership.

The exact interval requires approval.

## 6. Data Import Maintenance

For each historical or batch import:

1. Record source owner.
2. Record extraction time.
3. Record source hash.
4. Preserve raw data.
5. Review schema.
6. Review tags.
7. Review units.
8. Review quality.
9. Review duplicates.
10. Review gaps.
11. Review alignment.
12. Review reconciliation.
13. Record importer identity.
14. Record acceptance or rejection.

Do not overwrite the original source.

## 7. Database Maintenance

Define and approve:

- PostgreSQL vacuum and analyze policy.
- Index review.
- Data retention.
- Archive.
- Backup frequency.
- Backup encryption.
- Restore-test frequency.
- Capacity alert.
- Migration owner.
- Privileged-access review.

SQLite supports local development.

Do not use local SQLite as the unreviewed production database.

## 8. Forecast Dataset Maintenance

Maintain:

- Raw source manifest.
- Mapping version.
- Unit version.
- Quality-policy version.
- Aligned dataset version.
- Training period.
- Validation period.
- Excluded period.
- Source hashes.
- Correction record.
- Approver.

A correction must create a new version.

It must not erase the old evidence.

## 9. Model Maintenance

Monitor:

- MAE by horizon.
- RMSE by horizon.
- MAPE by horizon.
- Peak-demand error.
- Prediction interval coverage.
- Baseline comparison.
- Missing-feature rate.
- Outlier rate.
- Error by hour when implemented.
- Error by temperature band when implemented.
- Error during weather extremes.
- Data drift.
- Model drift.

Do not retrain because of one error.

First check:

- Source quality.
- Timestamp alignment.
- Unit changes.
- Operating changes.
- Weather-source changes.

Training must remain separate from live inference.

## 10. Model Release Maintenance

For each model release:

1. Record dataset evidence.
2. Record code commit.
3. Record dependencies.
4. Run chronological validation.
5. Compare baselines.
6. Run the integrity audit.
7. Record the artifact hash.
8. Retain the previous artifact.
9. Obtain model approval.
10. Update documentation.
11. Monitor after release.

The current repository has no formal model registry.

## 11. Risk and Suggestion Maintenance

Review after an approved policy change:

- Required reserve.
- Probability thresholds.
- Generation blocks.
- Startable count.
- Startup lead times.
- Unit status rules.
- Outage rules.
- Maintenance restrictions.
- Reason codes.
- Operator workflow.

Do not change a policy constant without Control Engineering approval.

## 12. Weather Maintenance

Monitor:

- Open-Meteo availability.
- MET Norway availability.
- Optional WeatherAPI quota.
- Forecast source count.
- Timestamp synchronization.
- Weighted point coverage.
- Field coverage.
- Terms and licenses.
- Map imagery.
- National Hurricane Center schema.
- Browser-side wind requests.

Review the demand-exposure weights before operational use.

## 13. SCADA and OSI Maintenance

### 13.1 Current file paths

Review:

- File schema.
- Source tag list.
- Quality values.
- Timestamp cadence.
- Duplicates.
- Gaps.
- Late intervals.
- Batch watermark.

### 13.2 Future OSI path

Review:

- Service identity.
- Read-only rights.
- Certificates.
- Firewall allowlist.
- Query limits.
- Point allowlist.
- Quality mapping.
- Watermark.
- Lag.
- Stale alarms.
- Retry and recovery.
- Audit logs.

Test read-only enforcement after each permission change.

## 14. Frontend Maintenance

Review:

- Supported browser.
- Supported resolution.
- Accessibility.
- Text labels.
- Status colors.
- Chart gaps.
- Tooltip fit.
- Map-provider changes.
- Responsive layouts.
- Bundle vulnerabilities.

Run manual 1366 by 768 validation after a layout change.

## 15. Dependency Maintenance

The backend uses minimum-version ranges.

It has no lock file.

Create an approved lock process.

The frontend uses `package-lock.json`.

Use `npm ci` for a release.

Record:

- Vulnerability result.
- License result.
- Updated package.
- Reason.
- Test result.
- Rollback.

## 16. Security Maintenance

Review:

- User access.
- Service accounts.
- Secret rotation.
- Certificate expiry.
- Firewall rules.
- Vulnerabilities.
- Upload security.
- Dataset integrity.
- Model integrity.
- Configuration integrity.
- Audit-log delivery.
- Backup encryption.
- Incident actions.

Security frequency requires approval.

## 17. Monitoring

Production monitoring is not implemented.

Monitor these groups:

| Group | Example signals |
| --- | --- |
| Application | Health, errors, response time |
| Database | Connections, query time, storage, backup |
| Weather | Provider state, source count, age |
| Grid | Source age, quality, missing fields |
| SCADA or OSI | Lag, watermark, query failures |
| Model | Artifact status, forecast age, error, drift |
| Risk | Unavailable rate, calibration |
| Storage | Upload, session, model, log, and database space |
| Security | Authentication, authorization, integrity failures |

Thresholds and alert routes require confirmation.

## 18. Escalation

Define:

- Severity levels.
- Support hours.
- Primary contact.
- Backup contact.
- Control-room contact.
- Cybersecurity contact.
- OT contact.
- Database contact.
- Model contact.
- Vendor contact.
- Maximum response time.
- Maximum restoration time.

Use:

```text
<APPROVED_ESCALATION_MATRIX>
```

until the contacts are assigned.

## 19. Documentation Maintenance

Each technical change must update the related document.

Examples:

| Change | Required document |
| --- | --- |
| API route or schema | `APIReference.md` |
| Environment setting | `ConfigurationReference.md` |
| Database field | `DatabaseDesign.md` and `DataDictionary.md` |
| SCADA mapping | `SCADAIntegrationGuide.md` |
| OSI design | `OSIIntegrationGuide.md` |
| Model feature or artifact | `ForecastingAndMLDesign.md` |
| Risk policy | `RiskAndSuggestionLogic.md` |
| Grid workflow | `GridOperationsLayer.md` |
| Frontend component | `FrontendGuide.md` |
| Test | `TestingAndValidation.md` |
| Security boundary | `SecurityGuide.md` |
| Release process | `DeploymentAndRelease.md` |

The component owner should approve its document.

## 20. Change and Review Record

For each controlled change, record:

- Identifier.
- Date.
- Component.
- Reason.
- Owner.
- Reviewer.
- Approver.
- Code commit.
- Configuration version.
- Test result.
- Deployment.
- Rollback.
- Documentation.

## 21. Handover Ownership Record

The receiving team must record:

- Named owners.
- Support contacts.
- Escalation path.
- Service hours.
- Release calendar.
- Maintenance windows.
- Data owners.
- Model approvers.
- Risk-policy approvers.
- Security approvers.
- OT change process.
- Documentation review date.

## 22. Required Confirmations

Confirm:

1. Named component owners.
2. Support hours.
3. Escalation times.
4. Maintenance frequencies.
5. Backup frequency.
6. Restore-test frequency.
7. Data retention.
8. Model review interval.
9. Security review interval.
10. Patch window.
11. Operator training owner.
12. Documentation owner.
