# Security Guide

## 1. Purpose

This guide states the current WGDSS security boundary.

It also defines controls that are required before production use.

WGDSS is not ready for a public or Operational Technology (OT) deployment.

## 2. Current Security Status

The repository supports:

- Local development.
- Demonstration.
- Historical replay.
- Isolated model experiments.

The repository does not provide:

- Application authentication.
- API authorization.
- Production Transport Layer Security (TLS).
- A secrets manager.
- A live SCADA or OSI transport.
- A production deployment package.
- Central security monitoring.

The `users` table is not an active authentication system.

## 3. Security Boundary

WGDSS must remain:

- Read only toward SCADA and OSI.
- Advisory toward operators.
- Unable to control generation equipment.

The browser must not connect to the OT network.

The API must not expose a write or command route.

The future source identity must have no write, control, acknowledgement, or
configuration permission.

## 4. Implemented Controls

| Control | Current status | Source |
| --- | --- | --- |
| Explicit local CORS origins | Implemented | `backend/app/core/config.py` |
| Wildcard CORS origin removal | Implemented by `cors_origins` property | `backend/app/core/config.py` |
| Request identifier | Implemented | `backend/app/main.py` |
| JSON logging option | Implemented | `backend/app/core/logging_config.py` |
| `Cache-Control: no-store` for API responses | Implemented | `backend/app/main.py` |
| `X-Content-Type-Options: nosniff` | Implemented | `backend/app/main.py` |
| `X-Frame-Options: DENY` | Implemented | `backend/app/main.py` |
| `Referrer-Policy: no-referrer` | Implemented | `backend/app/main.py` |
| Source hash and provenance | Implemented for imports and experiments | SCADA services |
| Duplicate-file protection | Implemented | SCADA import services |
| Model SHA-256 verification | Optional | Frozen model service |
| SCADA API: GET only, https, no redirects, fails closed | Implemented | `backend/app/telemetry/client.py` |
| Upload suffix check | Implemented | Live SCADA experiment API |
| Upload byte limit | Implemented | Live SCADA experiment API |
| Random upload staging name | Implemented | Live SCADA experiment API |
| Staged upload deletion | Implemented in a `finally` block | Live SCADA experiment API |
| Experiment isolation from main database | Implemented | Live SCADA experiment service |
| Environment-file Git exclusion | Implemented | `.gitignore` |
| Model and database Git exclusion | Implemented by patterns | `.gitignore` |

These controls are not a complete production security design.

## 5. Authentication

Authentication is not implemented.

The API accepts requests without a user identity.

Before production:

1. Select `<APPROVED_IDENTITY_PROVIDER>`.
2. Define an authentication protocol.
3. Require Multi-Factor Authentication when policy requires it.
4. Define session duration.
5. Define inactivity timeout.
6. Define emergency access.
7. Record authentication events.

Do not activate the existing `users` table as a password system without an
approved security design.

## 6. Authorization

Role-Based Access Control (RBAC) is proposed.

Possible roles require confirmation:

| Proposed role | Proposed capability |
| --- | --- |
| Viewer | View approved dashboard data |
| Control Engineer | Review advisory evidence |
| Data Importer | Import approved historical or batch data |
| Model Releaser | Promote an approved fitted artifact |
| Administrator | Manage application configuration |
| Auditor | Read audit evidence |

Authorization must run in the backend.

Do not rely on hidden frontend controls.

Operator acknowledgement and override are not implemented.

If added, they must require an authenticated identity and an approved role.

## 7. Service Accounts

Production service accounts are not defined.

Use separate identities for:

- FastAPI database access.
- Read-only SCADA or OSI access.
- Weather provider access when a key is required.
- Deployment automation.
- Backup and restore.
- Monitoring.
- Model artifact retrieval.

Each identity must have:

- One owner.
- One purpose.
- Least privilege.
- A rotation process.
- An expiry or review date.
- An audit record.

Do not share an interactive user account with a service.

## 8. Secret Storage

Local development reads backend values from `.env`.

The optional WeatherAPI key is a secret.

The current fitted demand model runs locally. It does not require a hosted AI
service key. Do not add an OpenAI, Gemini, Anthropic, or generic AI key unless a
reviewed backend adapter uses that exact setting.

Production secrets must use `<APPROVED_SECRETS_MANAGER>`.

Do not put a secret in:

- Git.
- `.env.example`.
- A `VITE_*` variable.
- A URL.
- A frontend bundle.
- A log.
- A screenshot.
- A test fixture.
- A model package.
- A dataset manifest.

Rotate a secret when exposure is suspected.

### Developer key procedure

1. Copy `backend/.env.example` to `backend/.env`.
2. Put the developer-owned provider key only in `backend/.env`.
3. Enable the related provider feature flag.
4. Restart the backend.
5. Verify the provider through `/api/v1/health`.
6. Confirm that logs and error responses do not contain the key.

For production, replace step 2 with injection from
`<APPROVED_SECRETS_MANAGER>`. A frontend `VITE_*` variable is not secret because
Vite includes it in client code.

## 9. Least Privilege

Apply least privilege to:

- Database rights.
- File-system paths.
- Model artifact paths.
- Upload staging.
- Experiment session storage.
- Log access.
- Backup access.
- Deployment automation.
- SCADA and OSI reads.

The future historian identity must access only approved points or attributes.

## 10. SCADA and OSI Read-Only Access

The future integration must:

1. Use a dedicated read-only identity.
2. Use an approved network path.
3. Validate the server certificate.
4. Restrict the allowed points or attributes.
5. Restrict retrieval methods.
6. Deny write methods.
7. Deny control methods.
8. Deny acknowledgement methods.
9. Log each query and failure.
10. Fail closed.

Complete a negative permission test.

The test must prove that a write attempt is denied.

Do not perform this test against production without approval.

## 11. Encryption and Certificates

Production TLS is not configured.

Production must encrypt:

- Browser-to-application traffic.
- Application-to-database traffic.
- Application-to-historian traffic.
- Backup transfer.
- Model artifact transfer.
- Secret transfer.

T&TEC must confirm:

- Certificate issuer.
- Trust stores.
- Host names.
- Renewal owner.
- Renewal interval.
- Expiry monitoring.
- Revocation process.
- Failure behavior.

Encryption at rest requires an approved platform design.

## 12. Network Segmentation

No production network design exists.

A proposed boundary contains:

- User network.
- Application zone.
- Database zone.
- Monitoring zone.
- OT integration zone.
- SCADA or OSI zone.

The approved firewall rule must record:

- Source.
- Destination.
- Port.
- Protocol.
- Direction.
- Purpose.
- Owner.
- Expiry or review date.

Do not allow inbound browser traffic into the OT zone.

## 13. Audit Logging

Current logs can contain:

- Request identifier.
- Method.
- Route.
- Status.
- Duration.
- Exceptions.
- Provider health.

Current data stores can contain:

- Source hash.
- Import evidence.
- Cleaned and raw experiment records.
- Forecast evidence.
- Risk and recommendation records.

Missing production audit functions include:

- Authenticated user identity.
- Authentication events.
- Authorization failures.
- Configuration changes.
- Model promotion events.
- Operator acknowledgement.
- Operator override.
- Audit-log integrity.
- Central retention.

Define redaction before central log collection.

## 14. Input Validation

FastAPI and Pydantic validate API fields.

The grid service rejects:

- Missing critical values.
- Non-numeric critical values.
- Negative critical values.
- Generation above available capacity.

The SCADA import path validates:

- Headers.
- Timestamps.
- Values.
- Quality.
- Duplicates.
- Gaps.
- Coverage.
- Required variables.

The Live SCADA upload validates:

- `.xlsx`, `.csv`, or `.zip` suffix.
- Configured byte limit.
- Non-empty content.

The upload path does not provide:

- Malware scanning.
- Archive decompression limit.
- Worksheet count limit.
- Row count limit.
- Formula-content policy.
- Authentication.
- Authorization.

Add these controls before production.

## 15. Upload and Experiment Storage

The API stages uploads with a random name.

It removes the staged file after processing.

The experiment repository can retain:

- Original source snapshot.
- Raw records.
- Cleaned records.
- Weather snapshot.
- Model inputs.
- Forecasts.
- Risk results.
- Test report.

`backend/var/live_scada_sessions/` is excluded from Git.

Define:

- Data classification.
- Storage encryption.
- Access control.
- Retention.
- Deletion.
- Backup.
- Export.
- Legal hold.

A transient untracked SQLite journal appeared during the initial audit.

It was absent after validation closed the database.

Inspect runtime database artifacts before packaging.

Exclude or preserve them only through an approved evidence process.

## 16. Dependency Security

The backend uses minimum-version ranges.

It has no lock file.

The frontend uses `package-lock.json`.

Required production controls:

- Approved dependency lock.
- Vulnerability scanning.
- License review.
- Patch policy.
- End-of-life monitoring.
- Software Bill of Materials.
- Build provenance.
- Approved package registry.

No vulnerability gate exists in current CI.

## 17. Dataset Integrity

Current SCADA imports and experiments use SHA-256 source hashes.

Raw records are preserved.

Production dataset control should add:

- Dataset release identifier.
- Source manifest.
- Mapping version.
- Unit version.
- Quality-policy version.
- Record count.
- Time range.
- Approver.
- Immutable storage.
- Retention.

Do not train from an unapproved or mutable dataset.

## 18. Model Integrity

Joblib deserialization can execute code from an untrusted package.

Use only internally built and approved artifacts.

The frozen model service can verify:

- Artifact schema.
- Model version.
- Feature order.
- Horizon set.
- Training cutoff.
- SHA-256 when configured.

Set:

```text
FROZEN_DEMAND_MODEL_ARTIFACT_SHA256
```

in a reviewed deployment.

The hash is optional in the current local default.

Production should require it.

## 19. Configuration Integrity

Configuration comes from environment values.

The repository has no signed configuration release.

Production should record:

- Configuration version.
- Environment.
- Approver.
- Effective time.
- Secret references.
- Non-secret values.
- Change ticket.
- Rollback version.

Do not log secret values.

## 20. Database Security

The local default is SQLite.

For PostgreSQL:

- Use a dedicated application identity.
- Grant only required rights.
- Encrypt traffic.
- Restrict network access.
- Disable public exposure.
- Encrypt backups.
- Test restore.
- Review retention.
- Audit privileged changes.

Do not enable `DB_ECHO` in production.

## 21. External Services

The application uses public weather, storm, and map services.

Review:

- Terms.
- Licensing.
- Quotas.
- User-Agent requirements.
- Availability.
- Data retention.
- Geographic request disclosure.
- Production suitability.

Map and weather requests can disclose user network and requested locations.

## 22. Environment Separation

Use separate:

- Development.
- Test.
- Staging.
- Production.

Do not share:

- Credentials.
- Databases.
- Upload storage.
- SCADA or OSI identities.
- Model artifact paths.
- Weather keys.
- Logs.
- Backups.

Production data must not enter development without approval and protection.

## 23. Security Monitoring and Escalation

Production monitoring is proposed.

Monitor:

- Failed authentication.
- Failed authorization.
- Unusual API traffic.
- Upload failures.
- Malware findings.
- Artifact hash failures.
- Dataset hash failures.
- Certificate expiry.
- Historian failures.
- Database failures.
- Configuration changes.
- Audit-log interruption.

Use:

- `<CENTRAL_LOG_PLATFORM>`.
- `<SECURITY_MONITORING_PLATFORM>`.
- `<SECURITY_ESCALATION_PATH>`.

## 24. Emergency Changes

An emergency change must:

1. Have an incident identifier.
2. Have an authorized approver.
3. Minimize scope.
4. Record the exact change.
5. Preserve the prior release.
6. Run minimum safe tests.
7. Verify no OT write path exists.
8. Record deployment time.
9. Complete a retrospective review.
10. Update documentation.

## 25. Security Acceptance

Production security approval must include:

1. Threat model.
2. Data classification.
3. Identity provider.
4. Roles.
5. Service accounts.
6. Network diagram.
7. Firewall rules.
8. TLS design.
9. Certificate process.
10. Secrets manager.
11. Upload security.
12. Dataset integrity.
13. Model integrity.
14. Configuration integrity.
15. Logging and monitoring.
16. Backup and recovery.
17. Vulnerability assessment.
18. Penetration test.
19. Incident response.
20. Read-only SCADA or OSI enforcement test.

## 26. Required Approvals

| Approval | Required owner |
| --- | --- |
| Identity and roles | `<CYBERSECURITY_OWNER>` |
| OT network boundary | `<OT_SECURITY_OWNER>` |
| SCADA or OSI service identity | `<OSI_SYSTEM_OWNER>` |
| Database security | `<DATABASE_SECURITY_OWNER>` |
| Secrets | `<PLATFORM_SECURITY_OWNER>` |
| Data classification | `<DATA_GOVERNANCE_OWNER>` |
| Model artifact process | `<MODEL_RISK_OWNER>` |
| Upload process | `<CYBERSECURITY_OWNER>` |
| Logging and retention | `<SECURITY_OPERATIONS_OWNER>` |
| Production release | `<CHANGE_AUTHORITY>` |
