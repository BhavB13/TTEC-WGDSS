# Working on WGDSS

Read [README.md](README.md) first, then the document for the part you are changing.

## Rules

- WGDSS is read-only and advisory. Never add anything that sends to SCADA.
- Never invent T&TEC or AspenTech OSI addresses, tags or formats.
- No secrets and no real T&TEC data in Git.
- Raw readings are never changed. Cleaning writes a copy with its reasons.
- Never show old, simulated or replayed figures as if they were live.
- A forecasting change needs a like-for-like test on weeks the model has not seen.
- Tables hold UTC without an offset. The API returns Trinidad time.

## Layout

- `backend/app/telemetry/`: SCADA API, cleaning, hourly averages, imports
- `backend/app/forecasting/`: weather inputs, models, training
- `backend/app/operations/`: live picture, risk, plans, history
- `backend/app/services/`: weather, map pictures, storms
- `backend/app/access/`: accounts, sign-in and roles. Every route needs a sign-in
  unless `api/router.py` lists it as public
- `backend/app/server/`: the installed program: service, HTTPS, backups, upgrades
- `installer/`: packing, the Windows installer and its test
- `backend/app/simulator/`: the stand-in SCADA API
- `backend/app/models/`: includes unused version 1 tables, kept so an upgrade
  never deletes stored data
- `frontend/src/tabs/`: one file per tab; `lib/` has the shared logic

Run the tests listed in the README. Say what you did not run.
