import type { FieldView, HourView, Overview } from "../lib/types";
import { HOUR_MS, toIso } from "../lib/time";

/** 14:20 on 20 May 2026 in Trinidad. */
export const NOW = Date.parse("2026-05-20T14:20:00-04:00");
const TOP = Math.floor(NOW / HOUR_MS) * HOUR_MS;
export const hourAt = (ahead: number) => toIso(TOP + ahead * HOUR_MS);

const field = (value: number): FieldView => ({
  value,
  observed_at: toIso(NOW - 20_000),
  state: "LIVE",
  held_back: [],
});

export function makeHour(ahead: number, chance: number): HourView {
  const risk = chance >= 80 ? "ACT" : chance >= 50 ? "PREPARE" : chance >= 20 ? "WATCH" : "NORMAL";
  return {
    hour: hourAt(ahead),
    hours_ahead: ahead,
    expected_mw: 1000 + ahead,
    lower_mw: 980,
    upper_mw: 1030,
    margin_mw: 50,
    chance_short_percent: chance,
    risk,
    planned_capacity_mw: 1100,
    planned_margin_mw: 50,
    planned_chance_short_percent: chance,
    planned_risk: risk,
  };
}

export function makeOverview(change: Partial<Overview> = {}): Overview {
  const hours = Array.from({ length: 24 }, (_, ahead) => makeHour(ahead, 0.4));
  return {
    state: "LIVE",
    reason: "All grid readings are up to date",
    simulated: false,
    fields: {
      current_demand_mw: field(1012.4),
      spinning_reserve_mw: field(88),
      online_capacity_mw: field(1100),
      available_capacity_mw: field(1300),
      temperature_c: field(29.4),
    },
    reserve_target_mw: 30,
    rules_confirmed: false,
    risk_as_of: toIso(NOW),
    risk_reason: null,
    helped_from: hourAt(1),
    early_risk_hours: [],
    too_late_hours: [],
    forecast: {
      available: true,
      reason: null,
      made_at: toIso(NOW - 60_000),
      demand_known_through: hourAt(0),
      weather_used: true,
      model_version: "v",
      peak: hours[4],
      hours,
    },
    plan: {
      version: 3,
      saved_at: null,
      author: null,
      note: "",
      actions: [],
      problems: [],
      highest_chance_percent: 0.4,
      short_by_mw: 0,
    },
    suggestion: {
      available: true,
      reason: null,
      needed: false,
      actions: [],
      highest_chance_before_percent: 0.4,
      highest_chance_after_percent: 0.4,
      short_by_mw: 0,
    },
    blocks: [
      {
        id: "small-fast-start",
        label: "Small fast-start set",
        unit_mw: 15,
        available_units: 3,
        lead_minutes: 20,
        confirmed: false,
      },
    ],
    replay_day: null,
    scada_problem: null,
    weather_problem: null,
    ...change,
  };
}

export const suggestedStart = {
  block_id: "small-fast-start",
  label: "Small fast-start set",
  units: 2,
  total_mw: 30,
  start_at: "2026-05-20T17:40:00-04:00",
  online_at: "2026-05-20T18:00:00-04:00",
  status: "PLANNED" as const,
  counted: true,
};
/** Risk at 18:00 that two small units would remove. */
export function riskyOverview(change: Partial<Overview> = {}): Overview {
  const base = makeOverview();
  const hours = base.forecast.hours.map((hour, ahead) => (ahead === 4 ? makeHour(4, 72) : hour));
  return {
    ...base,
    forecast: { ...base.forecast, hours },
    suggestion: {
      ...base.suggestion,
      needed: true,
      actions: [suggestedStart],
      highest_chance_before_percent: 72,
      highest_chance_after_percent: 9,
    },
    ...change,
  };
}
