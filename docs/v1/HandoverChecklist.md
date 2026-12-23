# Handover Checklist

## 1. Use

The delivering and receiving teams must complete this checklist together.

Record evidence for each completed item.

Do not mark an unknown value as complete.

**This is a handover of an unfinished program.** Live SCADA integration, OSI
historian integration, security, and production operations are NOT IMPLEMENTED.
Read [NotImplementedRegister.md](NotImplementedRegister.md) before starting this
checklist. Every item in that register needs a named owner before this checklist
can be closed.

## 2. Handover Record

| Item | Value |
| --- | --- |
| Repository | `https://github.com/BhavB13/TTEC-WGDSS.git` |
| Branch | `main` |
| Tag | `v1.0-handover-rc1` |
| Commit | Resolve with `git rev-list -n 1 v1.0-handover-rc1`; the SHA is also in the annotated tag message |
| Code-freeze commit | `bf488dc3d87b7f27e4bd7e2248f02f96ea34e349` (last application-code change) |
| Delivery date | `<DELIVERY_DATE>` |
| Delivering authority | `<DELIVERING_AUTHORITY>` |
| Receiving authority | `<RECEIVING_AUTHORITY>` |
| Known-risk acceptance | `<RISK_ACCEPTANCE_REFERENCE>` |
| Release evidence | [ReleaseRecord-v1.0-handover-rc1.md](ReleaseRecord-v1.0-handover-rc1.md) |
| Not-implemented register | [NotImplementedRegister.md](NotImplementedRegister.md) |
| Release state | `RELEASE CANDIDATE FOR TECHNICAL HANDOVER` — not operationally approved |
| Model artifact SHA-256 | `52c5c7363837a9d4d6c030c71319650a3480c448f9e29bf2c062e5873507bacf` |
| Alembic head | `4e1f2a3b5c84` |
| Rollback target | `pre-scada-baseline` |

## 3. Repository Access

- [ ] Confirm the repository URL.
- [ ] Confirm receiving-team read access.
- [ ] Confirm required write access.
- [ ] Confirm branch-protection rules.
- [ ] Confirm the handover branch.
- [ ] Confirm the handover commit.
- [ ] Confirm the handover tag.
- [ ] Record all active branches.
- [ ] Record all open pull requests.
- [ ] Record all uncommitted changes.
- [ ] Record all required untracked artifacts.
- [ ] Confirm no secret is tracked.
- [ ] Inspect runtime artifacts such as database journals.
- [ ] Archive or exclude runtime artifacts through an approved process.

## 4. Branches and Tags

- [ ] Record the default branch.
- [ ] Record the release branch.
- [ ] Record the model-release tag.
- [ ] Record the pre-handover rollback tag.
- [ ] Confirm tag ownership.
- [ ] Confirm merge authority.
- [ ] Confirm emergency branch process.

## 5. Build Verification

- [ ] Install the approved Python version.
- [ ] Install the approved Node.js version.
- [ ] Create the backend virtual environment.
- [ ] Install backend dependencies.
- [ ] Install frontend dependencies with `npm ci`.
- [ ] Run backend tests.
- [ ] Run Alembic upgrade on a test database.
- [ ] Run Alembic check.
- [ ] Run frontend tests.
- [ ] Run the frontend production build.
- [ ] Record all warnings.
- [ ] Record the CI run.
- [ ] Record build hashes when available.

## 6. Environment Configuration

- [ ] Copy `backend/.env.example` to an untracked `.env`.
- [ ] Create `frontend/.env.local` only when required.
- [ ] Verify every required setting.
- [ ] Confirm the database URL without recording its secret.
- [ ] Confirm CORS origins.
- [ ] Confirm timezone handling.
- [ ] Confirm weather-provider settings.
- [ ] Confirm grid provider.
- [ ] Confirm replay settings.
- [ ] Confirm stale-data settings.
- [ ] Confirm model path and hash.
- [ ] Confirm prototype policy labels.
- [ ] Record the configuration version.
- [ ] Record the restart requirement.

## 7. Secure Credential Transfer

- [ ] Confirm that no credential is in Git.
- [ ] Select the approved secrets transfer method.
- [ ] Transfer database credentials.
- [ ] Transfer weather-provider credentials when used.
- [ ] Transfer service-account references when approved.
- [ ] Transfer certificate references when approved.
- [ ] Confirm receiving-team access.
- [ ] Rotate temporary credentials.
- [ ] Record the transfer without recording secret values.

Production secret transfer is blocked until `<APPROVED_SECRETS_MANAGER>` and
the responsible owners are confirmed.

## 8. Database Access

- [ ] Record the current database engine.
- [ ] Record `DATABASE_URL` with credentials removed.
- [ ] Record the Alembic head.
- [ ] Confirm application database rights.
- [ ] Confirm administrator rights are separate.
- [ ] Back up the database.
- [ ] Test restore.
- [ ] Record the backup identifier.
- [ ] Record Recovery Point Objective (RPO).
- [ ] Record Recovery Time Objective (RTO).
- [ ] Record retention.
- [ ] Confirm the production PostgreSQL plan.
- [ ] Confirm PostgreSQL integration-test evidence.

## 9. SCADA Access

- [ ] Confirm that no live SCADA connector exists in the current release.
- [ ] Confirm current file-source owners.
- [ ] Confirm source hashes.
- [ ] Confirm source tags.
- [ ] Confirm engineering units or mark them unknown.
- [ ] Confirm quality mapping or mark it unknown.
- [ ] Confirm source timezone.
- [ ] Confirm interval semantics.
- [ ] Test file import.
- [ ] Test duplicate handling.
- [ ] Test irregular interval alignment.
- [ ] Review gaps and degraded hours.
- [ ] Confirm stale-data policy.
- [ ] Confirm future access is read only.
- [ ] Confirm that no control endpoint exists.

## 10. OSI Access

- [ ] Confirm the OSI or AVEVA PI product and version.
- [ ] Confirm the system owner.
- [ ] Confirm the approved read-only interface.
- [ ] Confirm the service identity.
- [ ] Confirm point or Asset Framework allowlist.
- [ ] Confirm units.
- [ ] Confirm quality mapping.
- [ ] Confirm recorded, interpolated, or summary retrieval mode.
- [ ] Confirm query limits.
- [ ] Confirm certificate and trust store.
- [ ] Confirm firewall path.
- [ ] Confirm source watermark.
- [ ] Test connection recovery.
- [ ] Test read-only enforcement.
- [ ] Record the negative write-permission test.

The current historian provider is disabled and transport-free.

## 11. Weather-Provider Access

- [ ] Confirm Open-Meteo access and terms.
- [ ] Confirm MET Norway User-Agent.
- [ ] Confirm replay-model sources.
- [ ] Confirm optional WeatherAPI status.
- [ ] Confirm WeatherAPI key transfer when enabled.
- [ ] Confirm National Hurricane Center access.
- [ ] Confirm weighted sampling points.
- [ ] Confirm prototype weight status.
- [ ] Confirm quotas.
- [ ] Confirm provider failure behavior.
- [ ] Confirm map imagery terms.
- [ ] Confirm browser-side wind requests.

## 12. Approved Model Artifact

- [ ] Record model version.
- [ ] Record artifact schema.
- [ ] Record artifact path.
- [ ] Record artifact SHA-256.
- [ ] Confirm the hash before load.
- [ ] Record feature profile.
- [ ] Record exact feature order.
- [ ] Record fitted preprocessing.
- [ ] Record training start and end.
- [ ] Confirm June exclusion for the current release.
- [ ] Record validation metrics.
- [ ] Record baseline comparison.
- [ ] Record uncertainty evidence.
- [ ] Run the integrity audit.
- [ ] Obtain model approval.
- [ ] Retain the prior approved artifact.

## 13. Training Dataset

- [ ] Record the dataset identifier or exact source hashes.
- [ ] Record source owners.
- [ ] Record extraction dates.
- [ ] Record raw storage.
- [ ] Record mapping version.
- [ ] Record unit version.
- [ ] Record quality-policy version.
- [ ] Record time range.
- [ ] Record row counts.
- [ ] Record duplicates and gaps.
- [ ] Record corrections.
- [ ] Confirm training, validation, and simulated-live separation.
- [ ] Confirm no future leakage.
- [ ] Confirm dataset approval.

## 14. Data Dictionary

- [ ] Review `DataDictionary.md`.
- [ ] Confirm demand definition.
- [ ] Confirm Total Available definition.
- [ ] Confirm Total Running Availability definition.
- [ ] Confirm Corrected System Spin definition.
- [ ] Confirm units.
- [ ] Confirm precision.
- [ ] Confirm null handling.
- [ ] Confirm quality handling.
- [ ] Confirm timezone.
- [ ] Confirm model use.
- [ ] Confirm risk use.
- [ ] Record each unresolved item.

## 15. Architecture Diagrams

- [ ] Review system context.
- [ ] Review component architecture.
- [ ] Review data flow.
- [ ] Review forecasting flow.
- [ ] Review risk and suggestion flow.
- [ ] Review read-only SCADA and OSI boundary.
- [ ] Confirm Mermaid diagrams render.
- [ ] Confirm no diagram shows an automatic control path.

## 16. API Documentation

- [ ] Review `APIReference.md`.
- [ ] Confirm each versioned route.
- [ ] Confirm hidden legacy aliases.
- [ ] Confirm request schemas.
- [ ] Confirm response schemas.
- [ ] Confirm status codes.
- [ ] Confirm time and unit fields.
- [ ] Confirm no SCADA control route exists.
- [ ] Confirm authentication status is clearly stated.
- [ ] Record API smoke-test evidence.

## 17. Backup and Restore Tests

- [ ] Back up the application database.
- [ ] Restore to a test environment.
- [ ] Verify the migration head.
- [ ] Verify record counts.
- [ ] Verify dashboard data.
- [ ] Back up the approved model artifact.
- [ ] Restore and hash the model artifact.
- [ ] Verify required configuration records.
- [ ] Record elapsed restore time.
- [ ] Record data loss window.
- [ ] Approve the result.

Production backup and restore are not implemented in the repository.

## 18. Test Results

- [ ] Record backend test count.
- [ ] Record frontend test count.
- [ ] Record migration result.
- [ ] Record frontend build result.
- [ ] Record security scan result.
- [ ] Record performance result.
- [ ] Record accessibility result.
- [ ] Record browser and viewport result.
- [ ] Record User Acceptance Testing (UAT).
- [ ] Record operational acceptance.
- [ ] Record all skipped tests.
- [ ] Record all warnings.

## 19. Known Issues

- [ ] Review `KnownRisksAndOpenDecisions.md`.
- [ ] Review `DocumentationAuditReport.md`.
- [ ] Review current worktree status.
- [ ] Review runtime artifact handling.
- [ ] Review legacy documentation.
- [ ] Review missing production controls.
- [ ] Review model limitations.
- [ ] Review data limitations.
- [ ] Review frontend test gaps.
- [ ] Assign each accepted risk.

## 20. Open Decisions

- [ ] Assign each decision owner.
- [ ] Set each due date.
- [ ] Record each approver.
- [ ] Record blocking decisions.
- [ ] Record deferred decisions.
- [ ] Link decisions to change records.
- [ ] Update documents after resolution.

## 21. Security Review

- [ ] Complete threat model.
- [ ] Complete data classification.
- [ ] Approve identity provider.
- [ ] Approve roles.
- [ ] Approve service accounts.
- [ ] Approve secrets storage.
- [ ] Approve TLS and certificates.
- [ ] Approve network segmentation.
- [ ] Approve SCADA and OSI read-only boundary.
- [ ] Approve upload security.
- [ ] Approve audit logging.
- [ ] Complete vulnerability assessment.
- [ ] Complete penetration test when required.
- [ ] Approve incident response.

## 22. Grid Operations Review

- [ ] Confirm aggregate field semantics.
- [ ] Confirm approved unit roster.
- [ ] Confirm unit status mapping.
- [ ] Confirm planned outage source.
- [ ] Confirm forced outage source.
- [ ] Confirm maintenance restrictions.
- [ ] Confirm reserve policy.
- [ ] Confirm risk thresholds.
- [ ] Confirm generation blocks.
- [ ] Confirm startup lead times.
- [ ] Confirm reason codes.
- [ ] Confirm acknowledgement workflow.
- [ ] Confirm override workflow.
- [ ] Confirm operator audit requirements.
- [ ] Confirm WGDSS remains advisory.

## 23. Operational Approval

- [ ] Assign operational authority.
- [ ] Approve operating procedures.
- [ ] Approve source freshness limits.
- [ ] Approve quality behavior.
- [ ] Approve forecast use.
- [ ] Approve risk use.
- [ ] Approve suggestion use.
- [ ] Approve escalation.
- [ ] Confirm no automatic control.
- [ ] Record approval reference.

## 24. Training

- [ ] Train application operators.
- [ ] Train support staff.
- [ ] Train data importers.
- [ ] Train model maintainers.
- [ ] Train release staff.
- [ ] Explain replay and simulated-live labels.
- [ ] Explain observed and forecast boundaries.
- [ ] Explain data quality and stale states.
- [ ] Explain generation-need probability.
- [ ] Explain advisory suggestions.
- [ ] Explain incident escalation.
- [ ] Record attendance and completion.

## 25. Documentation Review

- [ ] Review `docs/README.md`.
- [ ] Review System Overview.
- [ ] Review System Architecture.
- [ ] Review Technical Component Inventory.
- [ ] Review Installation Guide.
- [ ] Review Configuration Reference.
- [ ] Review API Reference.
- [ ] Review Database Design.
- [ ] Review Data Dictionary.
- [ ] Review SCADA and OSI guides.
- [ ] Review model and risk guides.
- [ ] Review Grid Operations guide.
- [ ] Review Frontend Guide.
- [ ] Review Operations Manual.
- [ ] Review Troubleshooting Guide.
- [ ] Review Testing and Validation.
- [ ] Review Security Guide.
- [ ] Review Deployment and Release.
- [ ] Review Maintenance and Ownership.
- [ ] Record the documentation review date.

## 26. Final Acceptance

- [ ] The receiving team can install WGDSS.
- [ ] The receiving team can configure WGDSS.
- [ ] The receiving team can start and stop WGDSS.
- [ ] The receiving team can trace one dashboard value to its source.
- [ ] The receiving team can import historical SCADA data.
- [ ] The receiving team can run model validation.
- [ ] The receiving team can run the isolated Live SCADA Test.
- [ ] The receiving team can restore the database.
- [ ] The receiving team can restore the model artifact.
- [ ] The receiving team understands all mock and replay labels.
- [ ] The receiving team understands the advisory-only boundary.
- [ ] The receiving team accepts the known risks.
- [ ] The receiving team accepts the open decisions.
- [ ] Required security approval exists.
- [ ] Required operational approval exists.
- [ ] Named authorities sign the transfer.

## 27. Sign-Off

| Role | Name | Date | Signature or reference |
| --- | --- | --- | --- |
| Delivering authority | `<NAME>` | `<DATE>` | `<REFERENCE>` |
| Receiving authority | `<NAME>` | `<DATE>` | `<REFERENCE>` |
| Application owner | `<NAME>` | `<DATE>` | `<REFERENCE>` |
| Control Engineering | `<NAME>` | `<DATE>` | `<REFERENCE>` |
| Cybersecurity | `<NAME>` | `<DATE>` | `<REFERENCE>` |
| OT or OSI owner | `<NAME>` | `<DATE>` | `<REFERENCE>` |
| Model approver | `<NAME>` | `<DATE>` | `<REFERENCE>` |
