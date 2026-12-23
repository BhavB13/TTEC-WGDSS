# Live picture, plans and replay

One server builds the live picture and sends it to every screen. The code is in
`backend/app/operations/`.

## Live picture

The server rebuilds the picture every five seconds and pushes it when something
changed. Every ten seconds without a change it sends a beat. If the picture
cannot be rebuilt, or has not been for 30 seconds, screens are told so instead.

| Address | Gives |
|---|---|
| `GET /api/v1/live/stream` | Server-sent events: `overview`, `problem`, `beat` |
| `GET /api/v1/live` | The same picture once |

The state decides what WGDSS will say:

| State | Forecast | Risk and suggestions |
|---|---|---|
| `LIVE` | Yes | Yes |
| `DELAYED`, readings late | Yes | Yes, with the time capacity was read |
| `DELAYED`, a new demand, online or available capacity reading is unconfirmed | Yes | Paused |
| `REPLAY`, no recent demand | Up to 2 hours old, then none | None |

In `REPLAY` the picture still holds the last good readings with their times, and
names an earlier day to look at. That day is never mixed into the live picture.

## Risk and plans

Risk is the chance that hourly average demand eats into the reserve target, if
online capacity stays as it is. Short peaks within an hour can go higher than
the hourly average.

There is one shared plan. It is stored in the database, so it survives a restart,
and every version is kept. Saving fails if someone else saved first.

| Address | Does |
|---|---|
| `POST /api/v1/plan/test` | Works out what a plan would do. Saves nothing |
| `POST /api/v1/plan` | Shares a plan with every screen |

- A start counts only for hours that begin after it is online.
- Once a start should be online, SCADA's capacity reading is trusted instead, so
  it is never counted twice.
- Starts beyond SCADA's available capacity are not counted. When that reading is
  missing, no start is counted.
- The suggestion uses the fewest megawatts that bring every hour below the watch
  level, begun as late as the first risky hour allows. With thousands of possible
  combinations it searches step by step and may use slightly more.

- Hours beginning before any unit could be online are left out of the suggestion
  and of the highest chance. `early_risk_hours` lists the risky ones if nothing
  starts, `too_late_hours` those that remain with the shared plan.

Reserve target, risk levels, block sizes and start times are placeholders until
T&TEC confirms them. Nothing in WGDSS can control plant.

## Replay

| Address | Gives |
|---|---|
| `GET /api/v1/history/days` | Stored days and how complete they are |
| `GET /api/v1/history/days/{day}` | That day's readings, forecasts and plans |

A past day shows the forecasts WGDSS stored at the time. They are never
recreated afterwards, because a newer model would look better than it was. The
last forecast of the night before is included to cover the first minutes. Days
imported from exports have hourly readings and no forecasts.
