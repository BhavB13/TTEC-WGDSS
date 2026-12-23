# The screens

Everyone opens the same address in a browser and sees the same data. Times are
always Trinidad time in 24-hour form, whatever the computer is set to.

## The top bar

It is on every tab and answers five questions: is the data live, what is demand,
what is the spinning reserve, when is the next peak, and is the reserve at risk.

| Data | Meaning | What to do |
|---|---|---|
| Live | Every grid reading is at most 3 minutes old | Use it |
| Delayed | A reading is late, or a sudden change is waiting for a second reading | Check the reading's age first |
| Test data | Readings come from the WGDSS simulator | Never use it for operations |
| SCADA down | No demand reading for 15 minutes | Do not plan from it. History offers the last complete day |
| No contact | This screen has lost the WGDSS server | Ignore every figure until it returns |

Risk is the chance that hourly demand cuts into the reserve target if online
capacity stays as it is: Watch from 20%, Prepare from 50%, Act from 80%.

## The tabs

- **Now:** what is happening, what to expect and what would help, in one sentence,
  with the last 12 hours and the next 24.
- **Map:** satellite cloud and rainfall, wind, storms, stations, substations, load
  centres and the 11 weather points. A bigger point counts for more in the
  forecast. Each screen remembers its own layers.
- **Forecast:** every hour with its likely range, risk and weather. Demand should
  fall inside the range 8 times in 10. Also shows how close recent forecasts were.
- **Generation plan:** copy the suggestion or build your own, and see its effect
  before sharing it. If someone else shares a plan while you edit, you are asked
  first. Sharing a plan starts nothing.
- **History:** replays any stored day as it looked at the time, with the forecast
  made then, not a newer one. Tick "Show what happened after" to see the rest of
  the day. It always says REPLAY.
- **System:** SCADA, weather and forecast health, and data gaps. Administrators also
  have settings, people, backups and the import for SCADA trend exports here.

## Hours that are too close

If the reserve is at risk sooner than any unit can start, WGDSS says so. Those
hours are left out of the suggestion and of the "highest chance" figures on the
Generation plan tab, because no new start can change them. They stay in the hourly
list and the top bar. If units already starting are what keeps the reserve safe in
those hours, the Now tab says that too.

## Notes

- The map markers for stations, substations and load centres are approximate, as
  they were in version 1. T&TEC should confirm them.
- Satellite pictures are the newest published. Rainfall is often some hours old.
- WGDSS gives advice only. It cannot start, stop or control anything.
