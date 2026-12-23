# Installing and looking after WGDSS

WGDSS is installed once, on one Windows server. Engineers open it in a browser and
need nothing installed. It runs as a Windows service and starts with the server.

## Before you begin

- A 64-bit Windows 10, Windows 11 or Windows Server 2019 or later that stays on.
  4 GB of free memory and 20 GB of free disk space are plenty to start with.
- An administrator of that server.
- For SCADA: the API address, how to sign in to it, and the tag names.
- Outgoing HTTPS from the server to these sites. Without them WGDSS still works,
  but forecasts use no weather and the map loses its pictures.

| Site | For |
|---|---|
| `*.open-meteo.com` | Weather and forecasts |
| `api.met.no` | Second weather source |
| `www.nhc.noaa.gov` | Hurricanes |
| `gibs.earthdata.nasa.gov` | Satellite pictures, cloud and rain |
| `tile.openstreetmap.org` | Street map |

## Install

1. Run `WGDSS-Setup-<version>.exe` on the server. Windows may warn that the
   publisher is unknown, because the installer is not signed yet. Compare its
   SHA-256 with the `.sha256` file that comes with it.
2. The page that opens asks for the first administrator. This works only on the
   server itself, so do it straight away.
3. On the System tab, open **Settings**. Enter the SCADA address and sign-in, press
   **Test connection**, and save when every tag has readings.
4. Add the older SCADA exports under **Add older SCADA exports**. WGDSS learns from
   them within minutes. Without them it needs eleven weeks of live readings first.
5. Under **People**, add an account for each engineer, and one viewer account for
   wall screens.

## Other computers

They use the address shown under **This program**, such as `https://SERVER:8443`.
The traffic is encrypted with a certificate made by WGDSS, so browsers warn until
it is trusted. Choose one:

- **Best:** have T&TEC issue a certificate for the server. Put the full paths of
  the PEM files in `settings.json` as `TLS_CERT_PATH` and `TLS_KEY_PATH`, let
  `NT SERVICE\WGDSS` read them, and restart the service.
- Or roll out `C:\ProgramData\WGDSS\tls\wgdss.crt` to the other computers as a
  trusted root certificate. Never copy `wgdss.key`.
- For a trial, compare the SHA-256 in the browser's warning with the one on the
  System tab before continuing.

The installer opens port 8443 in the Windows firewall for domain and private
networks. Do not make WGDSS reachable from the internet.

## Who can do what

| Role | Can |
|---|---|
| Viewer | See everything and test plans |
| Engineer | Also share plans |
| Administrator | Also change settings and accounts, import and back up |

A screen stays signed in for 30 days, so a wall screen does not go blank during a
shift. Fourteen hours after signing in, sharing and changing need the password
again. WGDSS records who changed what, under **People**.

## Where things are

| Place | Holds |
|---|---|
| `C:\Program Files\WGDSS` | The program |
| `C:\ProgramData\WGDSS\wgdss.db` | Readings, forecasts, plans and accounts |
| `C:\ProgramData\WGDSS\settings.json` | Settings, including the SCADA password |
| `C:\ProgramData\WGDSS\models` | Forecast models. WGDSS can make them again |
| `C:\ProgramData\WGDSS\backups` | Backups, unless another folder is set |
| `C:\ProgramData\WGDSS\logs` | `wgdss.log`, and `service.log` for starts and stops |

Only administrators and the WGDSS service can open the data folder.

The database grows by roughly 1 GB a year. The System tab warns when disk space is
low. Nothing is deleted automatically.

## Backups

WGDSS makes one every night around 3 am and keeps 14. The System tab shows the last
one and any failure. **Set the backup folder to another disk or server**: a backup on
the same disk does not help when that disk fails. On a network share, give the
server's computer account permission to write.

Passwords and keys for SCADA and weather are not in backups. Enter them again after
restoring on a new server. Ports and certificates also stay as they are on the server
you restore to.

After a restore everyone signs in again. If the backup reads SCADA from another address
than the present settings, WGDSS removes the saved SCADA password and stops collecting
until you enter the password for that address. A restore cut short by a power failure is
finished at the next start.

To put one back, open a command prompt as administrator:

```
cd "C:\Program Files\WGDSS"
WGDSS stop
WGDSS restore "C:\ProgramData\WGDSS\backups\wgdss-daily-....zip"
WGDSS start
```

The replaced database is kept beside the new one.

## Upgrade and remove

Run the newer installer over the old one. It backs up the database first if that has
to change, keeps all data and settings, and says so if WGDSS does not work
afterwards. If the database cannot be brought up to date, or the upgrade is cut
short, WGDSS puts the old one back. The installer shows the reason, and WGDSS tries
again every minute until it is corrected. To return to an older version, install it
and restore the backup named `wgdss-upgrade-...`.

Remove WGDSS under **Installed apps** in Windows. The data folder stays until you
delete it.

## When something is wrong

| You see | Do this |
|---|---|
| No page on the server | Run `WGDSS start` in a command prompt as administrator. It gives the reason |
| The server works, others do not | Check the address under **This program**, port 8443 and the firewall |
| SCADA down | System tab, **SCADA connection**, gives the reason |
| No forecast | System tab, **Forecast model**, gives the reason |
| Every administrator forgot the password | `WGDSS reset-password NAME` in a command prompt as administrator |

## Try it without SCADA

On a trial computer, open a command prompt in the program folder and run
`WGDSS simulator`. In Settings use the address `http://127.0.0.1:8100/readings`,
the sign-in **Token** and the token `simulator-only`. Every screen then says
**Test data**. Simulated and real readings cannot share a database, so do not do
this on the real server.

## Settings not on the page

Add them to `settings.json` by hand and restart the service. All names and defaults
are in `backend/app/core/config.py`. The useful ones are `HTTP_PORT` and
`HTTPS_PORT` (run the installer again after changing the second, so the firewall
follows), `TLS_CERT_PATH`, `TLS_KEY_PATH`, `TELEMETRY_RULES_JSON` for the limits used
to clean readings, and `LOG_LEVEL`.

## Building the installer

GitHub builds it on every change and tests it on a clean Windows server: install,
first run, crash, a taken port, backup and restore, upgrades that work and fail,
removal and return. Download it from
the **WGDSS installer** run under **Actions**.

To build it yourself, install Python 3.12, Node.js 22 and Inno Setup 6, then:

```
backend\venv\Scripts\python -m pip install -r backend\requirements-build.txt
powershell -File installer\build.ps1
```

Change the version in `backend/app/core/version.py`. To sign the installer, T&TEC
needs a code-signing certificate; sign both `WGDSS.exe` and the finished installer.
