# T&TEC Weather-Based Generation Decision Support System

The T&TEC Weather-Based Generation Decision Support System (WGDSS) is an
advisory application. It combines grid data, weather data, demand forecasts,
capacity risk, and operator guidance.

WGDSS does not control generation equipment. It does not send commands,
setpoints, or acknowledgements to Supervisory Control and Data Acquisition
(SCADA) systems.

## Handover Status — This Program Is Not Finished

This repository is handed over at tag `v1.0-handover-rc1` as an
**integration-ready prototype**, not as a completed product.

These are **NOT IMPLEMENTED**:

- Live SCADA integration.
- AspenTech OSI or AVEVA PI historian integration.
- Authentication and authorization.
- TLS, reverse proxy, and secrets management.
- Production PostgreSQL deployment, backup, and restore.
- Central logging, monitoring, and alerting.
- Unit-level status, outage, derate, and maintenance inputs.
- Formal model approval, registry, and drift monitoring.

Read [docs/NotImplementedRegister.md](docs/NotImplementedRegister.md) before
anything else. It lists every missing function, what must be built, and which
role owns it.

Read
[docs/ReleaseRecord-v1.0-handover-rc1.md](docs/ReleaseRecord-v1.0-handover-rc1.md)
for the validation evidence and the known limitations of this release.

Every reserve, threshold, capacity, unit, and quality value in this repository
is a project placeholder. None of them is a T&TEC engineering value.

## Current Status

The repository implements these functions:

- React and TypeScript control-room dashboard.
- FastAPI application programming interface (API).
- Local SQLite database and PostgreSQL-compatible SQLAlchemy configuration.
- Open-Meteo weather data with forecast consensus and fallback providers.
- Mock grid provider.
- Historical SCADA trend-export import and replay.
- Periodic SCADA file import.
- Isolated Excel, CSV, and ZIP SCADA snapshot experiments.
- Leakage-safe demand forecasting and frozen model inference.
- Capacity risk calculation.
- Advisory capacity planning.
- NASA Global Imagery Browse Services (GIBS) map layers.
- National Hurricane Center storm tracking.

The default dashboard is a demonstration system. It uses mock or replay data.
It is not a live T&TEC SCADA connection.

The future AspenTech OSI historian provider is a disabled boundary. It has no
transport implementation.

## Technology

Frontend:

- React 18.
- TypeScript 5.
- Vite 6.
- Leaflet 1.9.
- Chart.js 4.
- Tailwind CSS 3.

Backend:

- Python.
- FastAPI.
- Pydantic.
- SQLAlchemy 2.
- Alembic.
- pandas, NumPy, and scikit-learn.

## Start the Application

From the repository root on Windows:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\Start-WGDSS.ps1
```

The launcher starts:

- Dashboard: `http://localhost:5173`
- API: `http://localhost:8000`
- API schema: `http://localhost:8000/docs`

See [InstallationGuide.md](docs/InstallationGuide.md) for manual installation.
See [OperationsManual.md](docs/OperationsManual.md) for operating procedures.

## Documentation

Start with [docs/README.md](docs/README.md).

The canonical handover documents define:

- System scope and architecture.
- Components and files.
- Installation and configuration.
- API and database contracts.
- SCADA and OSI integration boundaries.
- Historical import and machine-learning procedures.
- Forecast, risk, and suggestion logic.
- Operations, security, testing, deployment, and maintenance.
- Known risks and open decisions.

Older design notes remain in `docs/` for traceability. The documentation audit
identifies their status.

## Validation

Run backend validation from `backend`:

```powershell
venv\Scripts\python.exe -m pytest -q
venv\Scripts\python.exe -m alembic check
```

Run frontend validation from `frontend`:

```powershell
npm test
npm run build
```

## Production Boundary

WGDSS is not production-ready.

Before production use, the responsible teams must confirm:

- SCADA and OSI tag semantics.
- Engineering units.
- Quality-code mappings.
- Read-only integration method.
- Reserve policy and generation block data.
- Authentication and authorization.
- Transport Layer Security (TLS).
- Secrets management.
- PostgreSQL deployment and backup.
- Monitoring and incident response.
- Model approval criteria.
- Operator acceptance.
