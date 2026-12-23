import type { Overview } from "../lib/types";
import { ago, clockSeconds, when } from "../lib/time";
import { RISK, STATE, chance, mw } from "../lib/words";
import { Mark, RiskMark } from "./Mark";

interface Props {
  overview: Overview | null;
  problem: string | null;
  now: number;
}

/** The same five answers, in the same place, on every tab. */
export default function StatusBar({ overview, problem, now }: Props) {
  const demand = overview?.fields.current_demand_mw;
  const spin = overview?.fields.spinning_reserve_mw;
  const state = overview ? STATE[overview.state] : null;
  const stale = Boolean(problem) || overview?.state === "REPLAY";
  const hours = overview?.forecast.hours ?? [];
  const worst = hours.reduce<(typeof hours)[number] | null>(
    (top, hour) =>
      hour.chance_short_percent != null &&
      (top === null || hour.chance_short_percent > (top.chance_short_percent ?? 0))
        ? hour
        : top,
    null,
  );
  const peak = overview?.forecast.available ? overview.forecast.peak : null;
  const target = overview?.reserve_target_mw ?? 0;
  const low = !stale && spin?.value != null && spin.value < target;
  const late =
    spin?.observed_at && (stale || spin.state !== "LIVE") ? `, ${ago(spin.observed_at, now)}` : "";
  const planned = overview?.plan.actions.length
    ? Math.max(...hours.map((hour) => hour.planned_chance_short_percent ?? 0))
    : null;

  return (
    <header className={`bar${stale ? " stale" : ""}`}>
      <div className="cell">
        <span className="label">Data</span>
        <span className="big">
          {problem ? (
            <Mark tone="critical">No contact</Mark>
          ) : overview?.simulated && !stale ? (
            <Mark tone="warning">Test data</Mark>
          ) : state ? (
            <Mark tone={state.tone}>{state.word}</Mark>
          ) : (
            <Mark tone="quiet">Starting</Mark>
          )}
        </span>
        <span className="note">
          {overview?.simulated ? "Simulator, not real. " : ""}
          {demand?.observed_at ? `Demand read ${ago(demand.observed_at, now)}` : "No demand read yet"}
        </span>
      </div>
      <div className="cell">
        <span className="label">System demand</span>
        <span className="big">
          {mw(demand?.value)} <small>MW</small>
        </span>
        <span className="note">
          {demand?.observed_at == null
            ? "No reading yet"
            : stale
              ? `Last reading, ${when(demand.observed_at, now)}`
              : demand.state === "LIVE"
                ? "Now"
                : `Read ${ago(demand.observed_at, now)}`}
        </span>
      </div>
      <div className="cell">
        <span className="label">Spinning reserve</span>
        <span className="big">
          {mw(spin?.value)} <small>MW</small>
        </span>
        <span className="note">
          {low ? (
            <Mark tone="critical">Below {mw(target)} MW target{late}</Mark>
          ) : (
            `Target ${mw(target)} MW${late}`
          )}
        </span>
      </div>
      <div className="cell">
        <span className="label">Next peak</span>
        <span className="big">
          {mw(peak?.expected_mw)} <small>MW</small>
        </span>
        <span className="note">
          {peak ? `${when(peak.hour, now)}, likely ${mw(peak.lower_mw)}–${mw(peak.upper_mw)}` : "No forecast"}
        </span>
      </div>
      <div className="cell">
        <span className="label">Reserve risk, next 24 h</span>
        <span className="big">
          <RiskMark risk={problem ? null : worst?.risk} />
        </span>
        <span className="note">
          {problem || !worst
            ? (problem ? "No contact with the server" : (overview?.risk_reason ?? "No forecast yet"))
            : worst.risk === "NORMAL"
              ? RISK.NORMAL.meaning
              : `${chance(worst.chance_short_percent)} at ${when(worst.hour, now)}` +
                (planned == null ? "" : `, ${chance(planned)} with the plan`)}
        </span>
      </div>
      <div className="cell clock">
        <span className="label">Trinidad time</span>
        <span className="big">{clockSeconds(now)}</span>
        <span className="note">Advice only, no control</span>
      </div>
    </header>
  );
}
