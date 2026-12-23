import { useMemo } from "react";

import DemandChart from "../components/DemandChart";
import { RiskMark } from "../components/Mark";
import { getAccuracy, getModel, getWeatherForecast } from "../lib/api";
import { chartHours } from "../lib/chartHours";
import { HOUR_MS, when } from "../lib/time";
import type { Overview } from "../lib/types";
import { useFetch } from "../lib/useFetch";
import { chance, mw } from "../lib/words";

const loadAccuracy = () => getAccuracy(7);
const SHOWN = [1, 2, 3, 6, 12, 24];

export default function Forecast({ overview, now }: { overview: Overview; now: number }) {
  const { data: weather } = useFetch(getWeatherForecast, 900_000);
  const { data: accuracy } = useFetch(loadAccuracy, 600_000);
  const { data: model } = useFetch(getModel, 600_000);
  const byHour = useMemo(
    () =>
      new Map(
        (weather ?? []).map((item) => [
          Math.floor(Date.parse(item.forecast_timestamp) / HOUR_MS),
          item,
        ]),
      ),
    [weather],
  );
  const { forecast } = overview;
  const start = Math.floor(now / HOUR_MS) * HOUR_MS;
  const planned = overview.plan.actions.some((item) => item.counted);

  return (
    <div className="forecast">
      <section className="panel">
        <h2>Next 24 hours</h2>
        <p className="why">
          {forecast.available
            ? `Made ${when(forecast.made_at!, now)} from demand up to ${when(
                forecast.demand_known_through!,
                now,
              )}${forecast.weather_used ? "" : ", without weather, so the range is wider"}.`
            : forecast.reason}
        </p>
        <DemandChart
          label="Demand forecast for the next 24 hours"
          actual={[]}
          hours={chartHours(forecast.hours)}
          from={start}
          to={start + 25 * HOUR_MS}
          marker={{ at: now, label: "Now" }}
        />
      </section>
      <section className="panel scroll grow">
        <table className="sticky">
          <thead>
            <tr>
              <th>Hour from</th>
              <th>Demand</th>
              <th>Likely range</th>
              <th>Spare above reserve</th>
              <th>Chance of cutting into reserve</th>
              <th>Risk</th>
              {planned ? <th>With the plan</th> : null}
              <th>Weather</th>
            </tr>
          </thead>
          <tbody>
            {forecast.hours.map((hour) => {
              const sky = byHour.get(Math.floor(Date.parse(hour.hour) / HOUR_MS));
              return (
                <tr key={hour.hour} className={hour === forecast.peak ? "peak" : undefined}>
                  <td>
                    {when(hour.hour, now)}
                    {hour.hour === forecast.peak?.hour ? <b className="tag">Peak</b> : null}
                  </td>
                  <td>{mw(hour.expected_mw)} MW</td>
                  <td>
                    {mw(hour.lower_mw)}–{mw(hour.upper_mw)} MW
                  </td>
                  <td>{hour.margin_mw == null ? "––" : `${mw(hour.margin_mw)} MW`}</td>
                  <td>{chance(hour.chance_short_percent)}</td>
                  <td>
                    <RiskMark risk={hour.risk} />
                  </td>
                  {planned ? (
                    <td>
                      <RiskMark risk={hour.planned_risk} />
                    </td>
                  ) : null}
                  <td>
                    {sky
                      ? `${sky.temperature_c.toFixed(0)} °C${
                          sky.rainfall_mm_hr >= 0.1 ? `, rain ${sky.rainfall_mm_hr.toFixed(1)} mm/h` : ""
                        }`
                      : "––"}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </section>
      <section className="panel">
        <h2>How far off are the forecasts?</h2>
        <table>
          <thead>
            <tr>
              <th>Hours ahead</th>
              {SHOWN.map((ahead) => (
                <th key={ahead}>{ahead}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>Average miss, last 7 days</td>
              {SHOWN.map((ahead) => {
                const row = accuracy?.find((item) => item.horizon_hours === ahead);
                return <td key={ahead}>{row ? `${row.mean_error_mw.toFixed(0)} MW` : "––"}</td>;
              })}
            </tr>
            <tr>
              <td>Average miss when tested on past weeks</td>
              {SHOWN.map((ahead) => (
                <td key={ahead}>
                  {model?.tested_error_mw[ahead] == null
                    ? "––"
                    : `${model.tested_error_mw[ahead].toFixed(0)} MW`}
                </td>
              ))}
            </tr>
            <tr>
              <td>Same hour last week, for comparison</td>
              {SHOWN.map((ahead) => (
                <td key={ahead}>
                  {model?.last_week_error_mw[ahead] == null
                    ? "––"
                    : `${model.last_week_error_mw[ahead].toFixed(0)} MW`}
                </td>
              ))}
            </tr>
          </tbody>
        </table>
      </section>
    </div>
  );
}
