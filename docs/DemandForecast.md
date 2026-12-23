# Demand forecast

WGDSS forecasts hourly average demand for the current hour and the next 24,
with an 80% range. The code is in `backend/app/forecasting/`.

## How it works

1. Demand and temperature come from the cleaned hourly SCADA table.
2. Weather is the average of the ECMWF and GFS forecasts at the 11 map points,
   combined with the point weights.
3. The model starts from usual demand for that hour (the last seven ordinary
   days) and predicts the departure from it. It averages two methods: ridge
   regression and a support-vector model.
4. There is a separate model for each distance between the newest complete
   demand hour and the hour being forecast. If SCADA runs an hour or two late,
   the model built for that delay is used. Beyond three hours no forecast is
   issued.
5. A second set of models needs no weather. It takes over when weather is
   missing or was downloaded more than 12 hours ago. Missing values are never replaced with a fixed temperature.

The range comes from errors on weeks the model had not seen, scaled by hour of
day. Risk uses the same errors: it is the chance that demand would eat into the
reserve target if online capacity stayed as it is now.

## Measured accuracy

The method was chosen on December 2025 to April 2026. It was then scored once on
15 April to 31 May 2026, refitting weekly. Figures are average errors in MW.
Weather is the forecast issued the day before.

| Hours ahead | WGDSS | Same hour last week | 80% range held |
|---|---|---|---|
| 1 | 12.1 | 25.8 | 83% |
| 3 | 15.2 | 26.0 | 81% |
| 6 | 18.1 | 26.2 | 80% |
| 12 | 20.6 | 26.7 | 78% |
| 24 | 20.3 | 26.5 | 78% |

These tests used demand up to one hour older than a live feed gives. SCADA exports
average 62 to 79 minutes at a time, so an hour rebuilt from them already holds
some of the next hour. Testing with the newest such hour gave 9.8, 13.8 and 17.5 MW
at 1, 3 and 6 hours, which is too good to be true. Live errors should fall between
the two. In a simulation of this effect they did, and training on exports cost
nothing on clean live readings.

WGDSS applies the same rule itself: while its history comes from exports, it tests,
sets its ranges and reports its errors with demand one hour older.

Limits of this evidence:

- It is one six-week period. June 2026 and a full year have not been tested.
- The demand history was recovered from an earlier WGDSS model, not from the
  original exports.
- Beyond 12 hours the range was slightly too narrow (77 to 78% instead of 80%).

## Map point weights

Weights are learned from demand at each retraining and used only when they
forecast at least 2% better than the hand-set ones on weeks they were not learned
from. On the available history
they did not (14.65 MW against 14.63), so the hand-set weights remain.
Neighbouring points warm up together, so demand alone cannot separate them well.
`GET /api/v1/forecast/model` gives the weights, their source and the reason.

## Retraining

WGDSS retrains weekly at about 2 am, or as soon as eleven weeks of history exist
if there is no model. The whole routine is first rehearsed without the days the active
model has not seen (up to two weeks). The new model takes over only if the rehearsal
forecast those days at least as well as the active model. To train now or go back one
model:

```
python scripts/train_forecast.py
python scripts/train_forecast.py --rollback
```

Models are plain numbers with a checksum in `FORECAST_MODEL_DIR`. Loading one
never runs stored code. A model trained on simulator readings is refused on real
ones.

## Yearly upkeep

Eid-ul-Fitr and Divali move each year. Check them against the official list and
add new dates with `FORECAST_EXTRA_HOLIDAY_DATES`.

## API

| Address | Gives |
|---|---|
| `GET /api/v1/forecast/accuracy?days=7` | Issued forecasts against actual demand |
| `GET /api/v1/forecast/model` | Active model, test errors and point weights |

The forecast runs when `SCADA_API_ENABLED=true`.
