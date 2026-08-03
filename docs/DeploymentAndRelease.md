# Deployment and Release

## 1. Purpose

This guide defines the current local release process.

It also defines the proposed production controls.

Do not describe the local launcher as a production deployment.

## 2. Current Deployment Status

Implemented:

- Windows PowerShell local launcher.
- FastAPI development server.
- Vite development server.
- Frontend production build.
- Alembic migrations.
- GitHub Actions validation.
- Frozen model artifact export and load.

Not implemented:

- Dockerfile.
- Docker Compose.
- Kubernetes.
- Windows service.
- Linux systemd service.
- Production reverse proxy.
- Production TLS.
- Production PostgreSQL deployment.
- Infrastructure as code.
- Central monitoring.
- Automated production promotion.

## 3. Current Local Launcher

From the repository root:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\Start-WGDSS.ps1
```

The launcher:

1. Locates the repository root.
2. Creates the backend virtual environment when needed.
3. Installs backend development requirements when needed.
4. Confirms npm is available.
5. Installs frontend packages when `node_modules` is absent.
6. Applies Alembic migrations.
7. Starts Uvicorn on `127.0.0.1:8000`.
8. Starts Vite on `127.0.0.1:5173`.
9. Waits for both services.
10. Opens the frontend unless `-NoBrowser` is supplied.

The launcher opens development terminal windows.

It does not provide process supervision.

## 4. Manual Local Build

### 4.1 Backend validation

From `backend`:

```powershell
.\venv\Scripts\python.exe -m pytest -q
.\venv\Scripts\python.exe -m alembic check
```

### 4.2 Frontend validation

From `frontend`:

```powershell
npm ci
npm test
npm run build
```

Frontend output:

```text
frontend/dist
```

The repository does not contain a production server for this directory.

## 5. Environments

Use separate environments.

| Environment | Purpose | Current status |
| --- | --- | --- |
| Development | Local coding and unit tests | Implemented |
| Test | Integration and automated validation | Partially implemented through CI |
| Staging | Production-like acceptance | Proposed |
| Production | Approved operator use | Proposed |

Do not share:

- Database credentials.
- Weather keys.
- SCADA or OSI identities.
- Upload storage.
- Model artifact paths.
- Logs.
- Backups.
- Secrets.

## 6. Release Inputs

A release package should contain:

- Reviewed source commit.
- Git tag.
- Backend dependency manifest.
- Frontend `package-lock.json`.
- Frontend build.
- Alembic migration set.
- Approved model artifact when changed.
- Model hash.
- Non-secret configuration manifest.
- Documentation.
- Test results.
- Release notes.
- Rollback plan.

The repository does not currently generate one signed release bundle.

## 7. Version Evidence

Record:

- Repository URL.
- Branch.
- Commit.
- Tag.
- Build time.
- Build environment.
- Python version.
- Node.js version.
- Backend dependency set.
- Frontend lock-file hash.
- Alembic head.
- Model version.
- Model artifact schema.
- Model SHA-256.
- Model training period.
- Dataset hashes.
- Configuration version.
- Test results.
- Known warnings.
- Approvers.

## 8. Build Process

### 8.1 Backend

The backend runs from Python source.

No Python wheel or executable package is defined.

Production packaging requires confirmation.

### 8.2 Frontend

`npm run build` performs:

1. TypeScript validation.
2. Vite bundling.

Use `npm ci` before a release build.

Do not use a development Vite server as the production web server.

### 8.3 Reproducibility gap

The frontend has a lock file.

The backend uses minimum-version ranges.

The backend has no lock file.

Create an approved backend dependency lock before production.

## 9. Database Migration

Before a migration:

1. Identify the current Alembic head.
2. Review each migration.
3. Back up the database.
4. Test the migration on a representative clone.
5. Run application tests.
6. Run API smoke tests.
7. Confirm rollback or restore.
8. Obtain database approval.

Apply:

```powershell
cd backend
.\venv\Scripts\python.exe -m alembic upgrade head
```

Verify:

```powershell
.\venv\Scripts\python.exe -m alembic check
```

Record the new head.

Do not use an Alembic downgrade as the only rollback method.

The local default uses SQLite.

Production PostgreSQL migration behavior is not tested in CI.

## 10. Model Release

Model training and runtime inference must remain separate.

Before model promotion:

1. Confirm the dataset version or exact source hashes.
2. Confirm the training period.
3. Confirm June exclusion for the current policy.
4. Confirm feature order.
5. Confirm fitted preprocessing.
6. Confirm chronological validation.
7. Confirm baseline comparison.
8. Confirm uncertainty evidence.
9. Run the integrity audit.
10. Record the artifact hash.
11. Retain the prior artifact.
12. Obtain model approval.

Export from `backend`:

```powershell
.\venv\Scripts\python.exe scripts\export_frozen_demand_model.py `
  --output var\models\wgdss-demand-v5.joblib
```

Pin the reviewed artifact:

```dotenv
FROZEN_DEMAND_MODEL_ARTIFACT_PATH=var/models/wgdss-demand-v5.joblib
FROZEN_DEMAND_MODEL_ARTIFACT_SHA256=<REVIEWED_DEPLOYMENT_SHA256>
```

Restart the backend after a model configuration change.

For the current technically validated prototype, use the exact hash recorded in
[MODEL_ARTIFACT_STATUS.md](MODEL_ARTIFACT_STATUS.md). Do not reuse that hash for
a different file or treat the pin as operational approval.

Confirm model status before releasing traffic.

## 11. Configuration Release

Do not store production secrets in a release package.

Create a non-secret configuration record with:

- Configuration version.
- Environment.
- Approved values.
- Secret references.
- Effective time.
- Change identifier.
- Approver.
- Rollback version.

Review every prototype policy value.

Do not promote an unconfirmed reserve or generation setting as approved.

## 12. Proposed Production Topology

This topology is proposed.

It is not implemented.

```mermaid
flowchart LR
    User["Operator Browser"]
    Proxy["Approved TLS Reverse Proxy"]
    Frontend["Static Frontend"]
    API["FastAPI Service"]
    DB["PostgreSQL"]
    Model["Read-Only Model Artifact Store"]
    Secrets["Approved Secrets Manager"]
    Logs["Central Logs and Metrics"]
    Historian["Approved Read-Only Historian Interface"]

    User --> Proxy
    Proxy --> Frontend
    Proxy --> API
    API --> DB
    API --> Model
    API --> Secrets
    API --> Logs
    Historian -.->|"read-only data"| API
```

The infrastructure and security teams must approve this topology.

## 13. Production Platform Requirements

Select and approve:

- Operating system.
- Python runtime.
- Static frontend server.
- FastAPI process manager.
- Reverse proxy.
- TLS.
- Identity provider.
- Authorization method.
- PostgreSQL platform.
- Secrets manager.
- Artifact store.
- Backup platform.
- Central logs.
- Metrics.
- Alerts.
- Health probes.
- Rate limits.
- Network zones.
- Read-only OT interface.
- Vulnerability scanning.
- Disaster recovery.

Use placeholders until each value is approved.

## 14. Release Approval

A production release should require:

| Change type | Required approval |
| --- | --- |
| Application code | `<APPLICATION_RELEASE_APPROVER>` |
| Database migration | `<DATABASE_APPROVER>` |
| Model artifact | `<MODEL_APPROVER>` |
| Risk policy | `<CONTROL_ENGINEERING_APPROVER>` |
| Unit or capacity roster | `<GENERATION_OPERATIONS_APPROVER>` |
| SCADA or OSI mapping | `<OT_OSI_APPROVER>` |
| Security boundary | `<CYBERSECURITY_APPROVER>` |
| Operator interface | `<CONTROL_ROOM_UAT_APPROVER>` |
| Production deployment | `<CHANGE_AUTHORITY>` |

One person can hold more than one role only when policy permits it.

## 15. Release Procedure

1. Freeze the release scope.
2. Review repository status.
3. Remove non-release runtime artifacts.
4. Review the diff.
5. Confirm no secret is tracked.
6. Run all automated tests.
7. Run migration checks.
8. Build the frontend.
9. Run security checks.
10. Review model evidence when changed.
11. Review policy configuration when changed.
12. Create release notes.
13. Create the rollback plan.
14. Obtain approvals.
15. Tag the commit.
16. Build in the approved environment.
17. Verify hashes.
18. Deploy to staging.
19. Run staging acceptance.
20. Approve production change.
21. Back up the production database.
22. Deploy the application.
23. Apply approved migrations.
24. Activate approved configuration.
25. Activate the approved model.
26. Run smoke tests.
27. Monitor.
28. Record completion.

## 16. Smoke Tests

After deployment:

1. Request `/`.
2. Request `/api/v1/health`.
3. Request `/api/v1/dashboard/snapshot`.
4. Confirm the application version.
5. Confirm the database head.
6. Confirm the model version and hash.
7. Confirm source, time, quality, and stale labels.
8. Open each frontend workspace.
9. Confirm the map base layer.
10. Confirm weather failure does not remove grid evidence.
11. Confirm missing TRA inhibits capacity risk.
12. Confirm capacity-plan evaluation is advisory.
13. Confirm no SCADA or equipment command route exists.

## 17. Application Rollback

1. Stop or drain new traffic.
2. Record the incident.
3. Restore the prior application release.
4. Restore compatible configuration.
5. Restore the prior model artifact and hash.
6. Restore the database when the migration is not backward compatible.
7. Start the service.
8. Run health checks.
9. Run dashboard smoke tests.
10. Confirm data-source state.
11. Record the rollback.

## 18. Model Rollback

1. Preserve the failing artifact and evidence.
2. Select the prior approved artifact.
3. Verify its hash.
4. Restore its path and hash configuration.
5. Restart the backend.
6. Confirm artifact metadata.
7. Run fixed inference samples.
8. Confirm the dashboard model label.
9. Record the rollback and reason.

Do not retrain inside the runtime process.

## 19. Database Rollback

Use the approved database recovery procedure.

Prefer a tested restore when a migration is destructive or incompatible.

Record:

- Backup identifier.
- Restore point.
- Data loss window.
- Migration head.
- Validation result.
- Approver.

Recovery Point Objective (RPO) and Recovery Time Objective (RTO) require
confirmation.

## 20. Emergency Change

An emergency change must:

1. Use an incident identifier.
2. Use an authorized approver.
3. Limit scope.
4. Preserve the prior release.
5. Run minimum safe tests.
6. Confirm the advisory and read-only boundary.
7. Record each command.
8. Monitor the result.
9. Roll back on failure.
10. Complete a retrospective review.

## 21. Monitoring After Release

Monitor:

- API health.
- Response time.
- Error rate.
- Database connections.
- Migration state.
- Weather-provider health.
- Grid-source age.
- Missing fields.
- Model artifact status.
- Forecast age.
- Risk unavailable rate.
- Upload failures.
- Disk use.
- Log delivery.

Production thresholds and escalation routes require confirmation.

## 22. Release Acceptance

A release must have:

- Reviewed code.
- Passing CI.
- Reviewed documentation.
- Migration evidence.
- Model approval when changed.
- Security approval when the boundary changed.
- Operator acceptance when the interface changed.
- Backup evidence.
- Rollback evidence.
- Named release owner.
- Known-risk acceptance.

## 23. Current Release Gaps

- No production package.
- No backend lock file.
- No PostgreSQL CI.
- No staging environment.
- No authentication.
- No TLS.
- No secrets manager.
- No central monitoring.
- No vulnerability gate.
- No production backup and restore test.
- No automated rollback.
- No formal model registry.
- No signed configuration release.

## 24. Required Confirmations

Confirm:

1. Deployment platform.
2. Operating system.
3. Host names.
4. TLS design.
5. Identity provider.
6. PostgreSQL service.
7. Secrets manager.
8. Artifact store.
9. Monitoring platform.
10. Backup platform.
11. RPO and RTO.
12. Maintenance window.
13. Approval workflow.
14. Emergency change authority.
15. Release owner.
16. Rollback authority.
