import { useCallback } from "react";

import DemandChart from "../components/DemandChart";
import { Mark, RiskMark } from "../components/Mark";
import { getDay, getModel, getWeather } from "../lib/api";
import { chartHours } from "../lib/chartHours";
import { HOUR_MS, ago, dayKey, when } from "../lib/time";
import type { Overview } from "../lib/types";
import { useFetch } from "../lib/useFetch";
import { weigh } from "../lib/weather";
import { FIELD, FIELD_ORDER, RISK, amount, chance, heldBack, mw, reachable } from "../lib/words";

interface Props {
  overview: Overview;
  now: number;
  /** Set when these figures can no longer be trusted. */
  problem: string | null;
  onOpen: (tab: "plan" | "history" | "forecast") => void;
}

/** One sentence: is there a problem, when, and what would help? */
function Headline({ overview, now, problem, onOpen }: Props) {
  const { suggestion, plan, forecast } = overview;
  if (problem)
    return (
      <section className="panel headline critical">
        <h1>Do not use this page yet.</h1>
        <p>{problem}. It will catch up by itself when contact returns.</p>
      </section>
    );
  if (overview.state === "REPLAY")
    return (
      <section className="panel headline critical">
        <h1>SCADA is not sending demand. Nothing on this page is live.</h1>
        <p>{overview.scada_problem ?? overview.reason}</p>
        {overview.replay_day ? (
          <button type="button" onClick={() => onOpen("history")}>
            Look at the last complete day
          </button>
        ) : null}
      </section>
    );
  if (!suggestion.available)
    return (
      <section className="panel headline quiet">
        <h1>Risk is not available right now.</h1>
        <p>{suggestion.reason}</p>
      </section>
    );
  const tooLate = overview.too_late_hours;
  const early = tooLate.length
    ? `Reserve is at risk ${from(tooLate[0], now)}, too soon for any start in WGDSS to help.`
    : null;
  // Safe only because of units that are already starting.
  const relied = early ? [] : overview.early_risk_hours;
  const relies = relied.length
    ? `Starts already under way are needed to keep the reserve ${from(relied[0], now)}.`
    : null;
  if (!suggestion.needed)
    return early ? (
      <section className="panel headline critical">
        <h1>{early}</h1>
        <p>After that, capacity is enough for the rest of the next 24 hours.</p>
      </section>
    ) : relies ? (
      <section className="panel headline warning">
        <h1>{relies}</h1>
        <p>After that, capacity is enough for the rest of the next 24 hours.</p>
        <button type="button" onClick={() => onOpen("plan")}>
          See the plan
        </button>
      </section>
    ) : (
      <section className="panel headline good">
        <h1>Enough capacity for the next 24 hours.</h1>
        <p>
          Highest chance of cutting into the {mw(overview.reserve_target_mw)} MW reserve:{" "}
          {chance(suggestion.highest_chance_before_percent)}, if online capacity stays as it is.
        </p>
      </section>
    );
  // The hours before a start could help are in `early`.
  const hours = reachable(forecast.hours, overview.helped_from);
  const first = hours.find((hour) => hour.risk && hour.risk !== "NORMAL");
  const worst = hours.reduce((top, hour) =>
    (hour.chance_short_percent ?? 0) > (top.chance_short_percent ?? 0) ? hour : top,
  );
  const risk = worst.risk ?? "WATCH";
  const covered = plan.actions.some((item) => item.counted) && plan.short_by_mw === 0;
  const tone = early ? "critical" : covered ? "good" : RISK[risk].tone;
  return (
    <section className={`panel headline ${tone}`}>
      <h1>
        {early ?? `${RISK[risk].meaning} ${from(first?.hour ?? worst.hour, now)}.`}
      </h1>
      <p>
        {early ? `${RISK[risk].meaning} again ${from(first?.hour ?? worst.hour, now)}. ` : ""}
        {relies ? `${relies} ` : ""}
        Highest chance {chance(worst.chance_short_percent)} at {when(worst.hour, now)}, if online
        capacity stays as it is.{" "}
        {covered
          ? `The shared plan brings this down to ${chance(plan.highest_chance_percent)}.`
          : suggestion.actions.length
            ? `Starting ${suggestion.actions
                .map((item) => `${item.units} × ${item.label} by ${when(item.start_at, now)}`)
                .join(" and ")} would bring it to ${chance(suggestion.highest_chance_after_percent)}.`
            : `${suggestion.reason}.`}
      </p>
      <button type="button" onClick={() => onOpen("plan")}>
        {covered ? "See the plan" : "Plan generation"}
      </button>
    </section>
  );
}

const from = (hour: string, now: number) =>
  Date.parse(hour) <= now ? "now" : `from ${when(hour, now)}`;

export default function Now({ overview, now, problem, onOpen }: Props) {
  const today = dayKey(now);
  const loadToday = useCallback(() => getDay(today), [today]);
  const { data: day } = useFetch(loadToday, 60_000);
  const { data: weather, error: weatherError } = useFetch(getWeather, 300_000);
  const demand = overview.fields.current_demand_mw;
  const actual = [...(day?.fields.current_demand_mw?.points ?? [])];
  if (demand.value != null && demand.observed_at)
    actual.push({ at: demand.observed_at, value: demand.value });
  const start = Math.floor(now / HOUR_MS) * HOUR_MS;
  const { data: model } = useFetch(getModel, 600_000);
  const area = weigh(weather, model?.point_weights);

  return (
    <div className="now">
      <Headline overview={overview} now={now} problem={problem} onOpen={onOpen} />
      <section className="panel grow">
        <h2>Demand: last 12 hours and next 24</h2>
        {overview.forecast.available ? null : (
          <p className="why">{overview.forecast.reason}</p>
        )}
        <DemandChart
          label="System demand over the last 12 hours with the forecast for the next 24"
          actual={actual.filter((point) => Date.parse(point.at) >= start - 12 * HOUR_MS)}
          hours={chartHours(overview.forecast.hours)}
          from={start - 12 * HOUR_MS}
          to={start + 25 * HOUR_MS}
          marker={{ at: now, label: "Now" }}
        />
      </section>
      <aside className="side">
        <section className="panel">
          <h2>Reserve risk by hour</h2>
          {overview.risk_reason ? (
            <p className="why">{overview.risk_reason}</p>
          ) : (
            <ul className="risk-list">
              {overview.forecast.hours.slice(0, 6).map((hour) => (
                <li key={hour.hour}>
                  <span>{when(hour.hour, now)}</span>
                  <RiskMark risk={hour.risk} />
                  <span className="number">{chance(hour.chance_short_percent)}</span>
                </li>
              ))}
            </ul>
          )}
          <button type="button" className="plain" onClick={() => onOpen("forecast")}>
            All 24 hours
          </button>
        </section>
        <section className="panel">
          <h2>SCADA readings</h2>
          <dl className="readings">
            {FIELD_ORDER.map((name) => {
              const item = overview.fields[name];
              return (
                <div key={name}>
                  <dt>{FIELD[name].name}</dt>
                  <dd>
                    <b className="number">
                      {amount(item.value, FIELD[name].unit)} {FIELD[name].unit}
                    </b>
                    {item.held_back.length ? (
                      <Mark tone="warning">New reading held: {heldBack(item.held_back)}</Mark>
                    ) : item.state === "LIVE" ? (
                      <small>{ago(item.observed_at, now)}</small>
                    ) : (
                      <Mark tone={item.state === "DELAYED" ? "warning" : "critical"}>
                        {item.observed_at ? ago(item.observed_at, now) : "No reading"}
                      </Mark>
                    )}
                  </dd>
                </div>
              );
            })}
          </dl>
        </section>
        <section className="panel">
          <h2>Weather now, weighted by demand area</h2>
          {area ? (
            <p className="weather">
              <b>{area.temperature_c?.toFixed(1) ?? "––"} °C</b>
              <span>Rain {area.rainfall_mm_hr?.toFixed(1) ?? "––"} mm/h</span>
              <span>Cloud {area.cloud_cover_percent?.toFixed(0) ?? "––"}%</span>
              <span>Wind {area.wind_speed_kmh?.toFixed(0) ?? "––"} km/h</span>
            </p>
          ) : (
            <p className="why">{weatherError ? "Weather is not available" : "Loading"}</p>
          )}
        </section>
      </aside>
    </div>
  );
}
