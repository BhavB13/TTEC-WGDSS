import { useCallback, useEffect, useMemo, useState } from "react";

import DemandChart from "../components/DemandChart";
import { getDay, getDays } from "../lib/api";
import { HOUR_MS, clock, dayKey, dayName, dayNoon, dayStart, when } from "../lib/time";
import type { FieldName, Point } from "../lib/types";
import { useFetch } from "../lib/useFetch";
import { FIELD, FIELD_ORDER, amount, mw } from "../lib/words";

const STEP_MS = 5 * 60_000;
/** How much of the day passes each second while playing. */
const SPEEDS = [15, 60, 180];

/** The newest reading at a moment, unless it is too old to describe it. */
function reading(points: Point[] | undefined, at: number, detail: string | undefined): Point | null {
  // An hourly average is known only once its hour is over.
  if (detail === "hours") at -= HOUR_MS;
  const oldest = at - (detail === "hours" ? HOUR_MS : HOUR_MS / 4);
  let low = 0;
  let high = points?.length ?? 0;
  while (low < high) {
    const middle = (low + high) >> 1;
    if (Date.parse(points![middle].at) <= at) low = middle + 1;
    else high = middle;
  }
  const found = low ? points![low - 1] : null;
  return found && Date.parse(found.at) > oldest ? found : null;
}

export default function History({ suggested, now }: { suggested: string | null; now: number }) {
  const { data: days, error } = useFetch(getDays, 600_000);
  const [picked, setPicked] = useState<string | null>(null);
  // Today is still being written, so start with the last finished day.
  const finished = days?.filter((item) => item.day < dayKey(now)).at(-1);
  const day = picked ?? suggested ?? (finished ?? days?.at(-1))?.day ?? null;
  const index = days?.findIndex((item) => item.day === day) ?? -1;

  if (error && !days) return <section className="panel">{error}</section>;
  if (days && !days.length)
    return (
      <section className="panel">
        <h2>No earlier days yet</h2>
        <p>Days appear here once SCADA readings are stored. Older exports can be added under System.</p>
      </section>
    );
  if (!day) return <section className="panel">Loading</section>;

  return (
    <div className="history">
      <div className="replay-banner">
        <b>REPLAY</b>
        <span>{dayName(dayNoon(day))}. This is not live.</span>
        <span className="spacer" />
        <button
          type="button"
          className="plain"
          disabled={index <= 0}
          onClick={() => setPicked(days![index - 1].day)}
        >
          Earlier day
        </button>
        <input
          type="date"
          aria-label="Day to replay"
          value={day}
          min={days?.[0]?.day}
          max={days?.at(-1)?.day}
          onChange={(event) => event.target.value && setPicked(event.target.value)}
        />
        <button
          type="button"
          className="plain"
          disabled={!days || index < 0 || index >= days.length - 1}
          onClick={() => setPicked(days![index + 1].day)}
        >
          Later day
        </button>
      </div>
      <Day key={day} day={day} now={now} />
    </div>
  );
}

function Day({ day, now }: { day: string; now: number }) {
  const load = useCallback(() => getDay(day), [day]);
  const { data: record, error } = useFetch(load);
  const from = dayStart(day);
  const to = Math.min(from + 24 * HOUR_MS, Math.max(from + STEP_MS, now));
  const [at, setAt] = useState(Math.min(from + 12 * HOUR_MS, to));
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(SPEEDS[1]);
  // Off: only what was known at the chosen time. On: with hindsight.
  const [after, setAfter] = useState(false);

  useEffect(() => {
    if (!playing) return;
    const timer = window.setInterval(
      () => setAt((value) => Math.min(to, value + (speed * 60_000) / 4)),
      250,
    );
    return () => window.clearInterval(timer);
  }, [playing, speed, to]);
  useEffect(() => {
    if (at >= to) setPlaying(false);
  }, [at, to]);

  const forecast = useMemo(
    () => record?.forecasts.filter((run) => Date.parse(run.made_at) <= at).at(-1) ?? null,
    [record, at],
  );
  const hours = useMemo(
    () => (forecast?.hours ?? []).map((hour) => ({ ...hour, hour: hour.at })),
    [forecast],
  );
  if (error) return <section className="panel">{error}</section>;
  if (!record) return <section className="panel">Loading</section>;

  const actual = new Map(record.hourly_demand.map((point) => [Date.parse(point.at), point.value]));
  const compared = (forecast?.hours ?? []).flatMap((hour) => {
    const real = actual.get(Date.parse(hour.at));
    const known = after || Date.parse(hour.at) + HOUR_MS <= at;
    return real == null || !known ? [] : [{ ...hour, real, miss: hour.expected_mw - real }];
  });
  const average = compared.reduce((sum, item) => sum + Math.abs(item.miss), 0) / compared.length;
  const demand = record.fields.current_demand_mw;
  const wait = demand?.detail === "hours" ? HOUR_MS : 0;
  const seen = (demand?.points ?? []).filter(
    (point) => after || Date.parse(point.at) + wait <= at,
  );
  const highest =
    demand && (after || Date.parse(demand.highest.at) + wait <= at)
      ? demand.highest
      : seen.reduce<Point | null>((top, point) => (!top || point.value > top.value ? point : top), null);
  const plan = record.plans.filter((item) => Date.parse(item.saved_at) <= at).at(-1);

  return (
    <>
      <section className="panel">
        <div className="player">
          <button type="button" onClick={() => {
            if (!playing && at >= to) setAt(from);
            setPlaying(!playing);
          }}>
            {playing ? "Pause" : "Play"}
          </button>
          <b className="number">{clock(at)}</b>
          <input
            type="range"
            aria-label="Time of day"
            aria-valuetext={clock(at)}
            min={from}
            max={to}
            step={STEP_MS}
            value={at}
            onChange={(event) => {
              setPlaying(false);
              setAt(Number(event.target.value));
            }}
          />
          <label>
            Speed{" "}
            <select value={speed} onChange={(event) => setSpeed(Number(event.target.value))}>
              {SPEEDS.map((minutes) => (
                <option key={minutes} value={minutes}>
                  {minutes < 60 ? `${minutes} min` : `${minutes / 60} h`} each second
                </option>
              ))}
            </select>
          </label>
        </div>
        <dl className="tiles">
          {FIELD_ORDER.map((name: FieldName) => {
            const field = record.fields[name];
            const point = reading(field?.points, at, field?.detail);
            return (
              <div key={name}>
                <dt>{FIELD[name].name}</dt>
                <dd>
                  {amount(point?.value, FIELD[name].unit)} <small>{FIELD[name].unit}</small>
                </dd>
              </div>
            );
          })}
          <div>
            <dt>{after ? "Highest demand that day" : "Highest demand so far"}</dt>
            <dd>
              {mw(highest?.value)} <small>MW{highest ? ` at ${clock(highest.at)}` : ""}</small>
            </dd>
          </div>
        </dl>
      </section>
      <section className="panel">
        <h2>
          {forecast
            ? `Demand, and what WGDSS had forecast at ${when(forecast.made_at, at)}`
            : "Demand"}
        </h2>
        <label className="tick">
          <input
            type="checkbox"
            checked={after}
            onChange={(event) => setAfter(event.target.checked)}
          />
          Show what happened after {clock(at)}
        </label>
        <DemandChart
          label={`Demand on ${dayName(dayNoon(day))} with the forecast made before ${clock(at)}`}
          actual={seen}
          hours={hours}
          from={from}
          to={from + 24 * HOUR_MS}
          marker={{ at, label: clock(at) }}
        />
        <p className="why">
          {forecast
            ? compared.length
              ? `This forecast was off by ${average.toFixed(0)} MW on average over ${compared.length} finished hours.`
              : "None of its hours had finished by this time."
            : "No forecast had been made by this time."}
          {plan
            ? ` Shared plan at the time: ${
                plan.actions.length
                  ? plan.actions
                      .map((item) => `${item.units} × ${item.block_id.replace(/-/g, " ")} at ${clock(item.start_at)}`)
                      .join(", ")
                  : "no starts"
              }${plan.author ? `, by ${plan.author}` : ""}.`
            : ""}
        </p>
      </section>
    </>
  );
}
