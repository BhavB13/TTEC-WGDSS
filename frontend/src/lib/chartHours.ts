import type { ChartHour } from "../components/DemandChart";
import type { HourView } from "./types";

/** Demand limit: capacity that would be online, less the reserve target. */
export function chartHours(hours: HourView[]): ChartHour[] {
  return hours.map((hour) => ({
    hour: hour.hour,
    expected_mw: hour.expected_mw,
    lower_mw: hour.lower_mw,
    upper_mw: hour.upper_mw,
    limit_mw: hour.margin_mw == null ? null : hour.expected_mw + hour.margin_mw,
    planned_limit_mw: hour.planned_margin_mw == null ? null : hour.expected_mw + hour.planned_margin_mw,
  }));
}

