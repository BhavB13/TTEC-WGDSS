# Operations Manual

## 1. Purpose and Boundary

Use this manual for local development, demonstration, historical replay, and
static SCADA tests.

WGDSS is advisory software.

WGDSS does not control generation equipment.

The repository does not contain an approved production deployment.

## 2. Permission Terms

| Term | Meaning |
| --- | --- |
| Local user | Can run the repository and write local files |
| Repository maintainer | Can review and change source code |
| Database administrator | Can back up, restore, and migrate the target database |
| Model owner | Can approve and release model artifacts |
| OT/OSI owner | Can approve read-only SCADA or historian access |
| Control engineering owner | Can approve reserve and recommendation policy |

The application has no active authentication or role enforcement.

These are process roles, not application roles.

## 3. Start WGDSS

**Purpose:** Start the local backend and frontend.

**Prerequisites:**

- Repository root is the current directory.
- Python and npm are installed.
- Local environment files are reviewed.
- Required source and model files are present.

**Required permissions:** Local user.

**Steps:**

1. Record the source state.

   ```powershell
   git branch --show-current
   git rev-parse HEAD
   git status --short
   ```

2. Start WGDSS.

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\Start-WGDSS.ps1
   ```

3. Wait for the backend and frontend windows.

**Expected result:** The script reports:

```text
WGDSS is ready at http://localhost:5173
```

**Verification:**

```powershell
Invoke-RestMethod http://localhost:8000/
Invoke-RestMethod http://localhost:8000/api/v1/health
```

Open `http://localhost:5173`.

**Failure response:** Read both service terminals. Then use
[TroubleshootingGuide.md](TroubleshootingGuide.md).

**Rollback:** Stop both services. Do not delete the database or virtual
environment until you identify the cause.

## 4. Start Services Manually

**Purpose:** Start one service at a time for diagnosis.

**Prerequisites:** Dependencies and migrations are installed.

**Required permissions:** Local user.

**Steps:**

1. Start the backend from `backend`.

   ```powershell
   .\venv\Scripts\python.exe -m alembic upgrade head
   .\venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```

2. Start the frontend from `frontend` in a second terminal.

   ```powershell
   npm run dev -- --host 127.0.0.1
   ```

**Expected result:** FastAPI listens on port 8000. Vite listens on port 5173.

**Verification:** Open `/api/v1/health` and the dashboard.

**Failure response:** Stop the failed process. Check the working directory,
environment file, and port.

**Rollback:** Stop both processes with `Ctrl+C`.

## 5. Stop WGDSS

**Purpose:** Stop local WGDSS processes.

**Prerequisites:** Identify the backend and frontend terminals.

**Required permissions:** Owner of the local processes.

**Steps:**

1. Press `Ctrl+C` in the FastAPI terminal.
2. Press `Ctrl+C` in the Vite terminal.
3. Close launcher-created terminals when they remain open.

**Expected result:** Ports 8000 and 5173 stop listening.

**Verification:**

```powershell
Get-NetTCPConnection -LocalPort 8000,5173 -ErrorAction SilentlyContinue
```

**Failure response:** Identify the owning process before you stop it.

```powershell
Get-NetTCPConnection -LocalPort 8000,5173 |
  Select-Object LocalPort,OwningProcess
```

**Rollback:** Not applicable. Run the start procedure to restore service.

## 6. Restart WGDSS

**Purpose:** Apply backend, frontend, or environment changes.

**Prerequisites:** Save any test evidence and record the replay cursor.

**Required permissions:** Local user.

**Steps:**

1. Complete the stop procedure.
2. Confirm that both ports are free.
3. Complete the start procedure.
4. Restore the required replay position through the dashboard or replay API.

**Expected result:** Both services use the new process state.

**Verification:** Check the health route, dashboard, source labels, and model
version.

**Failure response:** Revert only the configuration change that caused the
failure. Preserve source data.

**Rollback:** Restore the prior `.env` or `.env.local` from an approved local
copy. Restart again.

## 7. Health Check

**Purpose:** Determine whether the local application dependencies respond.

**Prerequisites:** Backend is running.

**Required permissions:** None in the current API.

**Steps:**

1. Request the root route.
2. Request the health route.
3. Review every component status.

```powershell
Invoke-RestMethod http://localhost:8000/
$health = Invoke-RestMethod http://localhost:8000/api/v1/health
$health | ConvertTo-Json -Depth 5
```

**Expected result:** Root status is `running`. Database status is `healthy`.
Optional providers can be `configured`, `disabled`, or `not_loaded`.

**Verification:** Request one dashboard snapshot.

```powershell
Invoke-RestMethod http://localhost:8000/api/v1/dashboard/snapshot
```

**Failure response:** Use the component `detail` and backend request identifier.

**Rollback:** Health checks do not change state.

## 8. Database Check

**Purpose:** Verify connection and migration state.

**Prerequisites:** Reviewed `DATABASE_URL`; backup before schema work.

**Required permissions:** Local user for SQLite. Database administrator for
PostgreSQL.

**Steps:**

1. Change to `backend`.
2. Check migration state.

   ```powershell
   .\venv\Scripts\python.exe -m alembic current
   .\venv\Scripts\python.exe -m alembic heads
   .\venv\Scripts\python.exe -m alembic check
   ```

3. Run a SQLAlchemy connection through the health route.

**Expected result:** Current and head revisions match
`4e1f2a3b5c84`. Alembic reports no new upgrade operations.

**Verification:** Health reports `Database connection available`.

**Failure response:** Stop write activity. Verify the URL and working
directory. Do not stamp a revision without a schema review.

**Rollback:** Restore the prior database backup and prior `DATABASE_URL`.
Migration downgrade requires a reviewed migration-specific procedure.

## 9. Weather Provider Check

**Purpose:** Verify normalized current and forecast weather.

**Prerequisites:** Backend has internet access to configured providers.

**Required permissions:** Local user. Provider credential owner when
WeatherAPI is enabled.

**Steps:**

1. Check provider health.
2. Request current weather.
3. Request one day of forecast.

```powershell
Invoke-RestMethod http://localhost:8000/api/v1/health
Invoke-RestMethod http://localhost:8000/api/v1/weather/current
Invoke-RestMethod "http://localhost:8000/api/v1/weather/forecast?days=1"
```

4. Check provider name, timestamp, source count, and aggregation coverage.

**Expected result:** Current weather returns required fields. Forecast returns
hourly items.

**Verification:** Compare the first forecast time with the dashboard time mode.

**Failure response:** Keep replay and grid functions available. Check timeout,
quota, User-Agent, and provider logs. Do not replace unknown weather with zero.

**Rollback:** Restore the previous provider configuration and restart. The
weather cache expires automatically.

## 10. SCADA Import Check

**Purpose:** Validate a historical SCADA export without row-number joins.

**Prerequisites:** Immutable CSV or ZIP source and database backup.

**Required permissions:** Local user with source read access and database write
access.

**Steps:**

1. Import one CSV when required.

   ```powershell
   cd backend
   .\venv\Scripts\python.exe scripts\import_scada_csv.py "<source.csv>"
   ```

2. Build normalized snapshots.

   ```powershell
   .\venv\Scripts\python.exe scripts\build_scada_snapshots.py
   ```

3. Review source hash, duplicate count, quality, coverage, anomaly flags, and
   missing fields.
4. Compare selected hourly values with the source intervals.

**Expected result:** Raw intervals and hourly snapshots retain source
provenance.

**Verification:** Run SCADA import, alignment, and June replay tests.

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_scada_import_service.py tests\test_scada_snapshot_service.py tests\test_scada_alignment_service.py
```

**Failure response:** Stop before feature construction. Keep the source
immutable. Correct mapping or quality configuration only after review.

**Rollback:** Restore the database backup. Do not delete a source file or edit
it in place.

## 11. Batch SCADA Export Check

**Purpose:** Process stable periodic exports through the batch boundary.

**Prerequisites:** Approved inbox directory and writable state path.

**Required permissions:** Read access to inbox; write access to state and
database.

**Steps:**

1. Put a completed export in the configured inbox.
2. Wait at least `SCADA_BATCH_FILE_STABLE_SECONDS`.
3. Run:

   ```powershell
   cd backend
   .\venv\Scripts\python.exe scripts\run_scada_batch.py
   ```

4. Review the state watermark and import report.

**Expected result:** One stable source is imported once.

**Verification:** Confirm the source hash and newest snapshot time.

**Failure response:** Move no file while the worker reads it. Review stability,
hash, parser, and state-file errors.

**Rollback:** Restore the prior state file and database backup only after you
confirm which imports committed.

## 12. OSI or Historian Connection Check

**Purpose:** Confirm the current fail-closed historian boundary.

**Prerequisites:** None for the current repository.

**Required permissions:** OT/OSI owner approval for any future connection.

**Steps:**

1. Confirm `HISTORIAN_READ_ONLY_ENABLED=false`.
2. Confirm `GRID_PROVIDER` is not `historian` unless an approved transport has
   been implemented.
3. Review `/api/v1/health`.

**Expected result:** The provider remains disabled or reports that no approved
transport exists.

**Verification:** Search logs for the configured grid provider.

**Failure response:** If the application claims live historian data, stop the
deployment and investigate. The current code cannot make that claim.

**Rollback:** Set `GRID_PROVIDER=mock` or the approved batch provider. Set
`HISTORIAN_READ_ONLY_ENABLED=false`. Restart.

## 13. Model Check

**Purpose:** Verify model identity, period policy, artifact integrity, and
forecast availability.

**Prerequisites:** Approved joblib artifact and optional reviewed SHA-256.

**Required permissions:** Local user for check. Model owner for release.

**Steps:**

1. Check the configured artifact path and hash.
2. Open the dashboard snapshot.
3. Review `model_status`, training start, training end, row count, and fallback
   reason.
4. Run the integrity audit when the source data is present.

   ```powershell
   cd backend
   .\venv\Scripts\python.exe scripts\audit_frozen_forecast_integrity.py
   ```

5. Run model tests.

   ```powershell
   .\venv\Scripts\python.exe -m pytest -q tests\test_frozen_snapshot_model_service.py tests\test_forecast_dataset_service.py
   ```

**Expected result:** The artifact hash matches when configured. Training ends
before the simulated-live period. Forecasts show model and baseline evidence.

**Verification:** Confirm that June or uploaded experiment records are not in
artifact training metadata.

**Failure response:** Do not refit automatically. Use the accepted baseline or
unavailable status.

**Rollback:** Restore the prior artifact and prior SHA-256. Restart the
backend. Verify the model version.

## 14. Data-Freshness Check

**Purpose:** Confirm that displayed evidence is recent enough for its mode.

**Prerequisites:** Dashboard snapshot is available.

**Required permissions:** None in the current API.

**Steps:**

1. Read `data_quality`.
2. Compare `observed_at`, `grid_observed_at`, and model issue time with the
   display clock.
3. Review `is_stale`, `grid_is_stale`, and age values.
4. Confirm whether the mode is replay, batch, mock, experiment, or forecast.

**Expected result:** Each value has a source, time, and quality label.

**Verification:** Change the replay cursor and confirm that the evidence times
change consistently.

**Failure response:** Do not use stale current TRA for capacity risk. Use
`DATA UNAVAILABLE` when critical evidence is absent.

**Rollback:** A freshness check does not change state.

## 15. Log Review

**Purpose:** Trace one request or startup failure.

**Prerequisites:** Access to backend standard output.

**Required permissions:** Local process owner or approved log reader.

**Steps:**

1. Record `X-Request-ID` from the failed API response.
2. Search the backend output for that identifier.
3. Review method, path, status, duration, and exception.
4. Remove credentials and source-sensitive values before you share logs.

**Expected result:** One request can be matched to one completion or exception
record.

**Verification:** Make one health request and find its request identifier.

**Failure response:** If logs are absent, verify `LOG_LEVEL` and process output.

**Rollback:** Restore the prior log level after diagnosis.

## 16. Local Backup

**Purpose:** Preserve recoverable local state before a destructive change.

**Prerequisites:** Backend is stopped.

**Required permissions:** File read access and approved backup write access.

**Steps:**

1. Record the Git commit and migration head.
2. Copy `backend/wgdss.db`.
3. Copy the active joblib artifact.
4. Copy reviewed environment files without exposing them.
5. Record hashes of the database and model artifact.
6. Store the backup in an approved location.

**Expected result:** Backup files and a manifest exist.

**Verification:** Compare hashes and open the manifest.

**Failure response:** Do not start a destructive operation.

**Rollback:** Not applicable. This procedure creates rollback material.

## 17. Local Restore

**Purpose:** Restore a reviewed local SQLite backup.

**Prerequisites:** Backend stopped; backup hash and migration revision known.

**Required permissions:** Local file write access.

**Steps:**

1. Copy the current database to a quarantine name.
2. Restore the backup as `backend/wgdss.db`.
3. Restore the matching model artifact and configuration.
4. Run `alembic current`.
5. Start the backend.

**Expected result:** Health is available and the expected data returns.

**Verification:** Run backend tests and inspect one dashboard snapshot.

**Failure response:** Stop the backend. Restore the quarantined database.

**Rollback:** Replace the failed restore with the quarantined pre-restore file.

PostgreSQL restore requires an approved database-administrator procedure. The
repository does not contain one.

## 18. Deployment

**Purpose:** Define the current deployment boundary.

**Prerequisites:** Approved deployment architecture.

**Required permissions:** Release owner and target-platform administrator.

**Steps:**

1. Run all backend tests.
2. Run Alembic check.
3. Run frontend tests and build.
4. Record source commit, migration head, model hash, and configuration.
5. Build `frontend/dist`.
6. Follow the approved external service procedure.

**Expected result:** A reviewed package exists.

**Verification:** Run health, API, dashboard, and smoke checks in the target.

**Failure response:** Do not use the Vite development server as production.

**Rollback:** Use the application rollback procedure.

No supported production service procedure exists in this repository.

## 19. Application Rollback

**Purpose:** Return to an approved source release.

**Prerequisites:** Approved prior commit, compatible database backup, and
matching model artifact.

**Required permissions:** Repository maintainer, release owner, and database
administrator when schema changed.

**Steps:**

1. Stop application traffic and processes.
2. Back up current state.
3. Check migration compatibility between releases.
4. Restore the approved source through the release process.
5. Restore or migrate the database through an approved procedure.
6. Restore the matching model artifact and hash.
7. Install locked dependencies.
8. Start and verify.

**Expected result:** The prior release and its compatible data respond.

**Verification:** Run release-specific tests and smoke checks.

**Failure response:** Stop. Do not force Alembic state with `stamp`.

**Rollback:** Restore the backup made at step 2.

## 20. Model Rollback

**Purpose:** Restore a prior approved forecast artifact.

**Prerequisites:** Prior artifact, SHA-256, metadata, and validation report.

**Required permissions:** Model owner and application operator.

**Steps:**

1. Stop the backend.
2. Preserve the current artifact.
3. Restore the prior artifact.
4. Set `FROZEN_DEMAND_MODEL_ARTIFACT_SHA256`.
5. Start the backend.

**Expected result:** Model status names the prior version and hash.

**Verification:** Run frozen-model tests and one forecast smoke check.

**Failure response:** Restore the preserved current artifact or use explicit
baseline status.

**Rollback:** Reverse steps 2 through 4.

## 21. Weather Provider Failure

**Purpose:** Keep the dashboard safe when an external weather source fails.

**Prerequisites:** Backend is running.

**Required permissions:** Local operator; configuration owner for changes.

**Steps:**

1. Check health and provider logs.
2. Check local quota status.
3. Confirm whether cached weather or another provider is active.
4. Keep the data-source and fallback labels visible.
5. Do not force repeated refreshes during an outage.

**Expected result:** The dashboard uses a valid fallback or shows weather as
degraded or unavailable.

**Verification:** Current and forecast endpoints identify their source.

**Failure response:** Keep grid and replay functions available. Escalate when
weather is required for a decision.

**Rollback:** Restore prior provider URLs and fallback settings.

## 22. Stale SCADA Data

**Purpose:** Prevent old telemetry from becoming current evidence.

**Prerequisites:** Grid or SCADA timestamp is available.

**Required permissions:** Operator and OT/OSI owner for source investigation.

**Steps:**

1. Compare observation time with the display clock.
2. Check quality and availability time.
3. Stop capacity-risk use when current TRA is stale.
4. Label the data as stale.
5. Investigate batch export or future read-only source delivery.

**Expected result:** No current risk claim uses stale TRA as current evidence.

**Verification:** Snapshot quality and capacity-plan status show unavailable or
stale.

**Failure response:** Use approved external operating procedures. WGDSS remains
advisory.

**Rollback:** Not applicable. New valid source data must clear the condition.

## 23. Missing OSI Data

**Purpose:** Handle absent source variables.

**Prerequisites:** Import or provider report exists.

**Required permissions:** OT/OSI data owner.

**Steps:**

1. Review `missing_fields`.
2. Review raw tag names and quality.
3. Confirm the approved tag map.
4. Do not infer Corrected System Spin from TRA and demand.
5. Do not invent TA, TRA, or units.

**Expected result:** Missing fields remain explicit.

**Verification:** API quality notes list the missing evidence.

**Failure response:** Mark dependent model or risk output unavailable.

**Rollback:** Restore the prior approved tag map only when the current map was
an unapproved change.

## 24. Database Failure

**Purpose:** Limit damage when the database is unavailable.

**Prerequisites:** Health reports database unhealthy.

**Required permissions:** Database administrator and application operator.

**Steps:**

1. Stop write operations.
2. Record the error and request identifier.
3. Verify `DATABASE_URL`.
4. Verify host, credentials, disk, and service through approved tools.
5. Restore service or database through the approved database procedure.
6. Run Alembic checks.

**Expected result:** Health reports database healthy.

**Verification:** Read replay status and one dashboard snapshot.

**Failure response:** Keep WGDSS unavailable. Do not redirect to an unknown
database.

**Rollback:** Restore prior connection configuration or approved backup.

## 25. Incident Escalation

**Purpose:** Transfer a fault with enough evidence for another team.

**Prerequisites:** Initial safe checks are complete.

**Required permissions:** Incident reporter.

**Steps:**

1. Record the time and user-visible effect.
2. Record source commit and branch.
3. Record active mode, cursor, and selected date.
4. Record database, provider, model, and source status.
5. Record request identifiers and sanitized logs.
6. Record source hashes without attaching restricted data to an unapproved
   channel.
7. Record actions already taken.
8. Send the record to `<approved incident contact>`.

**Expected result:** The receiving team can reproduce or isolate the issue.

**Verification:** The receiver acknowledges the incident.

**Failure response:** Use `<approved alternate escalation path>`.

**Rollback:** Do not make further changes unless the incident owner directs
them.

## 26. Operator Pre-Use Checklist

1. Confirm active mode.
2. Confirm displayed time.
3. Confirm source label.
4. Confirm data quality and freshness.
5. Confirm model version and status.
6. Confirm Current TRA evidence.
7. Confirm forecast uncertainty.
8. Confirm policy status.
9. Confirm `ADVISORY ONLY` text.
10. Use approved T&TEC procedures for every operational action.
