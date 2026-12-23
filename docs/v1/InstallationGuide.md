# Installation Guide

## 1. Purpose

Use this guide to install WGDSS for development, demonstration, replay, and
test work.

This repository does not contain a production service definition.

## 2. Verified Platforms

| Platform | Verification | Use |
| --- | --- | --- |
| Windows 10 or 11 with PowerShell | Implemented local launcher | Primary local development path |
| Ubuntu GitHub Actions runner | Continuous integration only | Automated test and build path |
| Other Linux distributions | Not verified | Requires confirmation |
| macOS | Not verified | Requires confirmation |

The repository does not contain Docker, Kubernetes, systemd, IIS, Nginx, or
Windows Service configuration.

## 3. Required Software

| Software | Verified version or rule | Purpose |
| --- | --- | --- |
| Git | No version is pinned | Source control |
| Python | 3.12 in continuous integration | Backend runtime |
| Node.js | 22 in continuous integration | Frontend toolchain |
| pip | Supplied with Python | Backend package manager |
| npm | Supplied with Node.js | Frontend package manager |
| SQLite | Supplied through Python | Default local database |
| PostgreSQL | Version not specified | Optional target database |

The checked local virtual environment was created with Python 3.13.2. This is
not a project support statement. Use Python 3.12 for a reproducible handover
installation because continuous integration tests that version.

## 4. Repository Setup

### 4.1 Clone the repository

```powershell
git clone https://github.com/BhavB13/TTEC-WGDSS.git
cd TTEC-WGDSS
```

### 4.2 Record the source state

```powershell
git branch --show-current
git rev-parse HEAD
git status --short
```

Do not remove uncommitted source data or model work.

## 5. Environment Files

The backend reads `backend/.env`.

The frontend reads `frontend/.env.local`.

Create the local files:

```powershell
Copy-Item .\backend\.env.example .\backend\.env
Copy-Item .\frontend\.env.example .\frontend\.env.local
```

Do not commit these local files.

The backend example contains every setting in
`backend/app/core/config.py`. It contains placeholders only.

The backend example already contains this local SQLite value:

```text
DATABASE_URL=sqlite:///./wgdss.db
```

Leave this frontend value blank when Vite and FastAPI run on the documented
local ports:

```text
VITE_API_BASE_URL=
```

See [ConfigurationReference.md](ConfigurationReference.md) before you enable a
weather fallback, a SCADA source, or a model artifact.

## 6. One-Command Windows Installation and Start

### 6.1 Prerequisites

- Run PowerShell from the repository root.
- Install Python 3.
- Install Node.js and npm.

### 6.2 Start

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\Start-WGDSS.ps1
```

Use this option when you do not want the script to open a browser:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\Start-WGDSS.ps1 -NoBrowser
```

The script performs these actions:

1. It creates `backend\venv` when the directory is absent.
2. It installs `backend\requirements-dev.txt` when required.
3. It runs `npm install` when `frontend\node_modules` is absent.
4. It applies all Alembic migrations.
5. It starts FastAPI on `127.0.0.1:8000`.
6. It starts Vite on `127.0.0.1:5173`.
7. It waits up to 30 seconds for each service.

The script reuses a service when its expected port already responds. Verify the
process identity when more than one repository copy exists.

## 7. Manual Backend Installation

### 7.1 Create the virtual environment

Run these commands from the repository root:

```powershell
cd backend
py -3.12 -m venv venv
.\venv\Scripts\python.exe -m pip install --upgrade pip
.\venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

If the `py` launcher is unavailable, use an approved Python 3.12 executable.

### 7.2 Configure the backend

```powershell
Copy-Item .env.example .env
```

Review `DATABASE_URL` before you continue.

### 7.3 Initialize the database

Apply the migration chain:

```powershell
.\venv\Scripts\python.exe -m alembic upgrade head
.\venv\Scripts\python.exe -m alembic current
.\venv\Scripts\python.exe -m alembic check
```

The expected migration head is:

```text
4e1f2a3b5c84
```

`DATABASE_AUTO_CREATE=true` calls SQLAlchemy `create_all()` during startup. Use
this only for local development. It is not a migration replacement.

### 7.4 Start FastAPI

```powershell
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Run this command from `backend`. A relative SQLite path depends on this working
directory.

## 8. Manual Frontend Installation

Open a second PowerShell window.

```powershell
cd frontend
npm ci
Copy-Item .env.example .env.local
npm run dev -- --host 127.0.0.1
```

`npm ci` uses `frontend/package-lock.json`.

Vite proxies `/api` to `http://127.0.0.1:8000`.

## 9. PostgreSQL Setup

PostgreSQL support is present through SQLAlchemy and `psycopg2-binary`.

Production PostgreSQL deployment is not verified.

An approved database administrator must provide:

- Host.
- Port.
- Database name.
- Service account.
- Password handling method.
- Transport encryption rule.
- Backup policy.

Use this pattern only:

```text
DATABASE_URL=postgresql+psycopg2://<user>:<password>@<host>:<port>/<database>
```

Then apply and verify migrations:

```powershell
cd backend
.\venv\Scripts\python.exe -m alembic upgrade head
.\venv\Scripts\python.exe -m alembic check
```

Do not copy a SQLite file into PostgreSQL. Use a reviewed data migration.

## 10. Test Execution

### 10.1 Backend

Run from `backend`:

```powershell
.\venv\Scripts\python.exe -m ruff check app scripts tests
.\venv\Scripts\python.exe -m pip_audit -r requirements.txt
.\venv\Scripts\python.exe -m pytest -q
.\venv\Scripts\python.exe -m alembic check
```

### 10.2 Frontend

Run from `frontend`:

```powershell
npm audit --audit-level=high
npm run typecheck
npm test
npm run build
```

The build command runs TypeScript validation before Vite creates
`frontend/dist`.

## 11. Production Build

Build the frontend:

```powershell
cd frontend
npm ci
npm run build
```

The output is `frontend/dist`.

The repository does not define:

- A supported production web server.
- A FastAPI process manager.
- TLS termination.
- Authentication.
- Service supervision.
- Central logging.
- Secret storage.

Do not call the local Uvicorn and Vite process a production deployment.

See [DeploymentAndRelease.md](DeploymentAndRelease.md).

## 12. Service Verification

Verify these addresses:

| Address | Expected result |
| --- | --- |
| `http://localhost:5173` | Dashboard HTML |
| `http://localhost:8000/` | Application identity JSON |
| `http://localhost:8000/api/v1/health` | Health JSON |
| `http://localhost:8000/api/v1/dashboard/snapshot` | Dashboard snapshot JSON |
| `http://localhost:8000/docs` | FastAPI OpenAPI page |

PowerShell checks:

```powershell
Invoke-RestMethod http://localhost:8000/
Invoke-RestMethod http://localhost:8000/api/v1/health
Invoke-RestMethod http://localhost:8000/api/v1/replay/status
```

Confirm that the dashboard labels replay, mock, forecast, and experimental data
correctly.

## 13. Service Shutdown

Press `Ctrl+C` in each backend and frontend terminal.

The launcher opens separate `cmd.exe` windows. Close those windows to stop the
processes.

Verify the stop:

```powershell
Get-NetTCPConnection -LocalPort 8000,5173 -ErrorAction SilentlyContinue
```

The command should return no listening process after a full stop.

## 14. Local Files Not Stored in Git

- `backend/.env`
- `frontend/.env.local`
- `backend/wgdss.db`
- `backend/var/models/*.joblib`
- SCADA source exports
- Live SCADA experiment sessions
- Upload staging files
- Log files
- `frontend/node_modules`
- `frontend/dist`

Transfer source data and model artifacts only through an approved method.

## 15. Common Installation Failures

| Symptom | Cause | Action |
| --- | --- | --- |
| Start script does not exist | PowerShell is outside the repository root | Change to the repository root |
| Python launcher uses an old path | The repository moved after `venv` creation | Delete only `backend\venv`, then recreate it |
| `npm` is not found | Node.js is absent or not on `PATH` | Install Node.js 22 or an approved equivalent |
| Backend import fails | Dependencies are incomplete | Install `requirements-dev.txt` |
| SQLite opens the wrong file | The backend started from the wrong directory | Start from `backend` |
| Migration fails | `DATABASE_URL` points to the wrong or inaccessible database | Stop, verify the URL, and restore the prior value |
| Port 8000 or 5173 is in use | Another service is listening | Identify the process before you stop it |
| Frontend cannot call the API | Vite proxy or `VITE_API_BASE_URL` is wrong | Use the documented ports or correct the API origin |
| Model is unavailable | The untracked joblib artifact is absent or fails its hash | Restore the approved artifact and hash |
| Weather is degraded | An external provider is unavailable or over its local limit | Use the status endpoint and preserve the last valid snapshot |

See [TroubleshootingGuide.md](TroubleshootingGuide.md) for diagnostic steps.

## 16. Installation Acceptance Criteria

Installation is complete when:

1. Alembic reports head `4e1f2a3b5c84`.
2. Backend tests pass.
3. Frontend tests pass.
4. The frontend build passes.
5. The root and health endpoints respond.
6. The dashboard loads one internally consistent snapshot.
7. Data source and time labels are visible.
8. No real credential exists in a tracked file.
