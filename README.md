# WGDSS

WGDSS (Weather-Based Generation Decision Support System) helps T&TEC control
engineers see electricity demand coming and decide when more generation is needed.
It reads SCADA and the weather, forecasts demand for the next 24 hours, and shows
the chance of cutting into the reserve. **It gives advice only. It has read-only
access to SCADA and cannot control anything.**

## How it works

```
SCADA API ─► raw readings ─► cleaned ─► hourly averages ─┐
                                                         ├─► forecast ─► risk ─► every screen
weather services ─► 11 weighted points ──────────────────┘
```

One server does all of this and keeps the history. Engineers open it in a browser.
Only the server needs the internet and SCADA access.

| Document | About |
|---|---|
| [Installation](docs/Installation.md) | Installing, accounts, backups, upgrades, faults |
| [Screens](docs/Screens.md) | What each tab shows and what the states mean |
| [Live SCADA API](docs/LiveScadaApi.md) | Connecting to SCADA, cleaning rules, the simulator |
| [Demand forecast](docs/DemandForecast.md) | Method, measured accuracy, training |
| [Live picture and replay](docs/LivePictureAndReplay.md) | States, risk, plans, history |
| [Version 1 documents](docs/v1/README.md) | The previous system |

## Install it

Run `WGDSS-Setup-<version>.exe` on one Windows server and follow the page that opens.
The [installation guide](docs/Installation.md) has the details and where to get it.

## Run it for development

Needs Windows, Python 3.12 and Node.js 22.

```
START_WGDSS.cmd
```

It installs what is missing and opens http://localhost:5173, which first asks you to
make an administrator. The API is described
at http://localhost:8000/docs. Settings go in `backend/.env`; copy
`backend/.env.example` to begin. Without SCADA settings WGDSS says SCADA is down.
To try it with made-up readings, follow
[Trying it without T&TEC](docs/LiveScadaApi.md#trying-it-without-ttec).

## Test it

```
cd backend
venv\Scripts\python -m pytest -q
venv\Scripts\python -m ruff check .
venv\Scripts\python -m alembic check

cd frontend
npm test
npm run typecheck
npm run build
```

## Not ready for operations until

- T&TEC supplies its SCADA API details. No real connection has been made yet.
- T&TEC confirms the reserve target, risk levels, unit sizes and start times.
  The present ones are placeholders and the screens say so.
- The original October 2025 to June 2026 exports are loaded and June is checked.
- T&TEC has a paid Open-Meteo plan. The free service is for non-commercial use.
- T&TEC's IT staff have reviewed it, issued a certificate for the server, and
  preferably signed the installer.
