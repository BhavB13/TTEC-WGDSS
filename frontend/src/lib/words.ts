import type { ActionView, DataState, FieldName, Risk } from "./types";

export type Tone = "good" | "warning" | "serious" | "critical" | "quiet";

export const RISK: Record<Risk, { word: string; tone: Tone; meaning: string }> = {
  NORMAL: { word: "Normal", tone: "good", meaning: "Enough capacity" },
  WATCH: { word: "Watch", tone: "warning", meaning: "Reserve could run short" },
  PREPARE: { word: "Prepare", tone: "serious", meaning: "Reserve is likely to run short" },
  ACT: { word: "Act", tone: "critical", meaning: "Reserve will almost certainly run short" },
};

export const ICON: Record<Tone, string> = {
  good: "✓",
  warning: "!",
  serious: "▲",
  critical: "✕",
  quiet: "–",
};

export const STATE: Record<DataState, { word: string; tone: Tone }> = {
  LIVE: { word: "Live", tone: "good" },
  DELAYED: { word: "Delayed", tone: "warning" },
  REPLAY: { word: "SCADA down", tone: "critical" },
};

export const FIELD: Record<FieldName, { name: string; unit: string }> = {
  current_demand_mw: { name: "System demand", unit: "MW" },
  spinning_reserve_mw: { name: "Spinning reserve", unit: "MW" },
  online_capacity_mw: { name: "Online capacity", unit: "MW" },
  available_capacity_mw: { name: "Available capacity", unit: "MW" },
  temperature_c: { name: "Temperature sensor", unit: "°C" },
};
export const FIELD_ORDER = Object.keys(FIELD) as FieldName[];

export const ACTION: Record<ActionView["status"], string> = {
  PLANNED: "Planned",
  STARTING: "Should be starting",
  CHECK: "Check it is online",
  UNKNOWN: "Waiting for SCADA",
};

const HELD: Record<string, string> = {
  unconfirmed_jump: "sudden change, waiting for a second reading",
  isolated_spike: "a single spike",
  stuck: "the value has stopped changing",
  out_of_range: "outside normal limits",
  source_quality_bad: "marked bad by SCADA",
  timestamp_in_future: "wrong time stamp",
  unit_not_recognised: "unknown unit",
};
export const heldBack = (codes: string[]) =>
  [...new Set(codes.map((code) => HELD[code] ?? code.replace(/_/g, " ")))].join(", ");

const whole = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
export const mw = (value: number | null | undefined) =>
  value == null ? "––" : whole.format(value);
export const amount = (value: number | null | undefined, unit: string) =>
  value == null ? "––" : unit === "MW" ? whole.format(value) : value.toFixed(1);

/** Never claims certainty: the error history cannot support 0% or 100%. */
export function chance(percent: number | null | undefined): string {
  if (percent == null) return "––";
  if (percent < 1) return "under 1%";
  if (percent > 99) return "over 99%";
  return `${Math.round(percent)}%`;
}

/** Hours that a new start could still change. */
export const reachable = <T extends { hour: string }>(hours: T[], from: string | null): T[] =>
  from === null ? hours : hours.filter((hour) => Date.parse(hour.hour) >= Date.parse(from));
