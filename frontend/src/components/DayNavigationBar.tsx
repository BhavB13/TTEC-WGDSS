import { useMemo, useState } from "react";

import type { DashboardTimeContext } from "../types/dashboard";

export default function DayNavigationBar({
  context,
  provenance,
  busy = false,
  onSelectDate,
  onReturnToLatest,
}: {
  context: DashboardTimeContext | null;
  provenance: {
    data_mode: string;
    source_provider: string;
    source_observation_time?: string | null;
    source_available_at?: string | null;
    latest_complete_timestamp?: string | null;
    forecast_issue_time?: string | null;
    source_age_seconds?: number | null;
    is_stale?: boolean;
    model_version?: string | null;
    status: string;
    advisory_only: boolean;
  } | null;
  busy?: boolean;
  onSelectDate: (selectedDate: string) => Promise<void>;
  onReturnToLatest: () => Promise<void>;
}) {
  const [dateError, setDateError] = useState("");
  const dates = context?.available_dates ?? [];
  const available = useMemo(() => new Set(dates), [dates]);
  const min = context?.available_start ?? "2026-06-01";
  const max = context?.available_end ?? context?.active_date ?? "2026-06-30";
  const selected = context?.selected_date ?? max;
  const selectedIndex = dates.indexOf(selected);
  const isLatest = selected === max;

  const chooseDate = async (candidate: string) => {
    if (!available.has(candidate)) {
      setDateError(
        "That date does not contain a complete five-tag SCADA replay day.",
      );
      return;
    }
    setDateError("");
    try {
      await onSelectDate(candidate);
    } catch (cause) {
      setDateError(
        cause instanceof Error ? cause.message : "Unable to seek replay date.",
      );
    }
  };

  const moveDay = (offset: number) => {
    const candidate = dates[selectedIndex + offset];
    if (!candidate) return;
    void chooseDate(candidate);
  };

  return (
    <section className="mode-bar" aria-label="June replay day navigation">
      <div className="day-navigation-controls">
        <button
          type="button"
          onClick={() => moveDay(-1)}
          disabled={busy || selectedIndex <= 0}
          aria-label="Previous available day"
        >
          ‹
        </button>
        <label>
          <span>June replay date</span>
          <input
            type="date"
            min={min}
            max={max}
            value={selected}
            disabled={busy}
            onChange={(event) => {
              void chooseDate(event.target.value);
            }}
          />
        </label>
        <button
          type="button"
          onClick={() => moveDay(1)}
          disabled={
            busy
            || selectedIndex < 0
            || selectedIndex >= dates.length - 1
          }
          aria-label="Next available day"
        >
          ›
        </button>
        <button
          type="button"
          disabled={busy || isLatest}
          onClick={() => {
            setDateError("");
            void onReturnToLatest().catch((cause) => {
              setDateError(
                cause instanceof Error
                  ? cause.message
                  : "Unable to return to the latest replay interval.",
              );
            });
          }}
        >
          Return to Latest SCADA
        </button>
      </div>

      <div className={`mode-evidence ${isLatest ? "present" : "replay-day"}`}>
        <strong>
          {isLatest
            ? "LATEST · SIMULATED-LIVE REPLAY"
            : "HISTORICAL · AS-OF LIVE REPLAY"}
        </strong>
        <span>{context?.selected_date ?? "Resolving date"}</span>
        <span>{context ? `${context.granularity} · ${context.record_count} records` : "Resolving records"}</span>
        <span className="mode-source">{context?.source ?? "Resolving source"}</span>
        {provenance ? (
          <>
            <span>{provenance.data_mode.replace(/_/g, " ")}</span>
            <span>{provenance.source_provider}</span>
            <span>{provenance.model_version ?? provenance.status}</span>
            <span
              title={[
                provenance.source_observation_time
                  ? `Observed ${formatTimestamp(provenance.source_observation_time)}`
                  : null,
                provenance.source_available_at
                  ? `Available ${formatTimestamp(provenance.source_available_at)}`
                  : null,
                provenance.forecast_issue_time
                  ? `Issued ${formatTimestamp(provenance.forecast_issue_time)}`
                  : null,
              ]
                .filter(Boolean)
                .join(" · ")}
            >
              {provenance.is_stale
                ? `STALE · ${formatAge(provenance.source_age_seconds)}`
                : `Source age ${formatAge(provenance.source_age_seconds)}`}
            </span>
            {provenance.advisory_only ? <span>ADVISORY ONLY</span> : null}
          </>
        ) : null}
        {dateError || context?.notice ? <em>{dateError || context?.notice}</em> : null}
      </div>
    </section>
  );
}

function formatAge(seconds?: number | null) {
  if (seconds === null || seconds === undefined) return "unknown";
  if (seconds < 60) return `${seconds}s`;
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m`;
  return `${Math.floor(seconds / 3600)}h ${Math.floor((seconds % 3600) / 60)}m`;
}

function formatTimestamp(value: string) {
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString();
}
