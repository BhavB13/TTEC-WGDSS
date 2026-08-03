import { useEffect, useMemo, useState, type ReactNode } from "react";

import {
  getLatestLiveScadaSession,
  getLiveScadaExperimentStatus,
  runLiveScadaSession,
  uploadLiveScadaSession,
} from "../services/api";
import type {
  LoadForecastPoint,
  OperationalTrendPoint,
  ReplayDashboard,
} from "../types/dashboard";
import type {
  LiveScadaExperimentStatus,
  LiveScadaTestSession,
  SnapshotHourlyPoint,
} from "../types/liveScadaExperiment";
import ReplayLoadChart from "./ReplayLoadChart";

type EvaluationMode = "LATEST_AS_LIVE" | "HOLDOUT_REPLAY";

export default function LiveScadaTest() {
  const [status, setStatus] = useState<LiveScadaExperimentStatus | null>(null);
  const [session, setSession] = useState<LiveScadaTestSession | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [useWeather, setUseWeather] = useState(true);
  const [evaluationMode, setEvaluationMode] =
    useState<EvaluationMode>("LATEST_AS_LIVE");
  const [holdoutHours, setHoldoutHours] = useState(6);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void load();
  }, []);

  async function load() {
    setBusy(true);
    setError(null);
    try {
      const experimentStatus = await getLiveScadaExperimentStatus();
      setStatus(experimentStatus);
      if (experimentStatus.latest_session_id) {
        setSession(await getLatestLiveScadaSession());
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Experiment unavailable");
    } finally {
      setBusy(false);
    }
  }

  async function execute(source: "upload" | "configured") {
    setBusy(true);
    setError(null);
    try {
      const options = { useWeather, evaluationMode, holdoutHours };
      const next =
        source === "upload"
          ? selectedFile
            ? await uploadLiveScadaSession(selectedFile, options)
            : null
          : await runLiveScadaSession(options);
      if (!next) {
        throw new Error("Select an Excel, CSV, or ZIP snapshot first");
      }
      setSession(next);
      setStatus(await getLiveScadaExperimentStatus());
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Session failed");
    } finally {
      setBusy(false);
    }
  }

  const replay = useMemo(
    () => (session ? buildExperimentReplay(session) : null),
    [session],
  );
  const boundary =
    session?.evaluation?.inference_boundary ??
    session?.source.latest_valid_timestamp ??
    null;
  const point = session?.inference_snapshot;
  const activeForecasts =
    session?.forecasts.length
      ? session.forecasts
      : session?.reference_forecasts ?? [];
  const peakRisk = Math.max(
    0,
    ...(session?.risk.flatMap((item) =>
      item.generation_need_probability == null
        ? []
        : [item.generation_need_probability * 100],
    ) ?? []),
  );

  return (
    <section className="grid h-full min-h-0 w-full min-w-0 grid-rows-[auto_minmax(0,1fr)] gap-3 overflow-hidden">
      <div className="rounded-xl border border-cyan-500/25 bg-slate-900/85 p-2.5">
        <div className="grid min-w-0 items-start gap-2 xl:grid-cols-[minmax(18rem,0.9fr)_minmax(0,2.2fr)]">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <p className="text-xs font-bold uppercase tracking-[0.2em] text-cyan-300">
                SCADA Model Test Bench
              </p>
              <Badge text="Experimental" tone="amber" />
              <Badge text="Read only" tone="cyan" />
            </div>
            <p className="mt-1 text-[11px] leading-snug text-slate-400">
              {session
                ? "Immutable import · frozen-model inference · isolated from training and June replay"
                : "Import an immutable OSI trend export and issue a forecast with the released model. No uploaded row enters training or the normal June replay database."}
            </p>
          </div>

          <div className="grid min-w-0 items-start gap-2 lg:grid-cols-[minmax(13rem,1fr)_auto_auto]">
            <label className="flex min-h-11 min-w-0 cursor-pointer items-center rounded-lg border border-dashed border-slate-600 bg-slate-950/65 px-3 py-1.5 hover:border-cyan-400/60">
              <input
                type="file"
                accept=".xlsx,.csv,.zip"
                className="sr-only"
                onChange={(event) =>
                  setSelectedFile(event.target.files?.[0] ?? null)
                }
              />
              <span className="min-w-0">
                <span className="block text-[11px] uppercase tracking-wider text-slate-400">
                  SCADA source
                </span>
                <span className="block truncate text-xs font-semibold text-slate-100">
                  {selectedFile?.name ?? "Choose .xlsx, .csv, or .zip"}
                </span>
              </span>
            </label>
            <button
              type="button"
              onClick={() => void execute("upload")}
              disabled={busy || !selectedFile}
              className="min-h-11 rounded-lg border border-cyan-400/45 bg-cyan-500/15 px-4 py-1.5 text-xs font-semibold text-cyan-50 hover:bg-cyan-500/25 disabled:cursor-not-allowed disabled:opacity-40"
            >
              {busy ? "Processing..." : "Import & forecast"}
            </button>
            {status?.configured_source ? (
              <button
                type="button"
                onClick={() => void execute("configured")}
                disabled={busy}
                className="min-h-11 rounded-lg border border-slate-600 bg-slate-800/70 px-3 py-1.5 text-xs font-semibold text-slate-200 hover:border-cyan-400/45 disabled:opacity-40"
              >
                Run configured source
              </button>
            ) : null}
          </div>
        </div>

        <div className="mt-2 flex flex-wrap items-center gap-2 border-t border-slate-800 pt-2">
          <div className="flex rounded-lg border border-slate-700 bg-slate-950/70 p-1">
            <ModeButton
              active={evaluationMode === "LATEST_AS_LIVE"}
              onClick={() => setEvaluationMode("LATEST_AS_LIVE")}
            >
              Latest as live
            </ModeButton>
            <ModeButton
              active={evaluationMode === "HOLDOUT_REPLAY"}
              onClick={() => setEvaluationMode("HOLDOUT_REPLAY")}
            >
              Accuracy holdout
            </ModeButton>
          </div>
          {evaluationMode === "HOLDOUT_REPLAY" ? (
            <label className="flex items-center gap-2 text-xs text-slate-300">
              Hold out
              <select
                value={holdoutHours}
                onChange={(event) => setHoldoutHours(Number(event.target.value))}
                className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1 text-slate-100"
              >
                {[3, 6, 12].map((hours) => (
                  <option key={hours} value={hours}>
                    {hours} hours
                  </option>
                ))}
              </select>
            </label>
          ) : null}
          <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-300">
            <input
              type="checkbox"
              checked={useWeather}
              onChange={(event) => setUseWeather(event.target.checked)}
              className="h-4 w-4 accent-cyan-400"
            />
            Include weighted Trinidad weather when time-aligned
          </label>
          <span className="ml-auto text-[11px] text-slate-400">
            50 MB maximum · source archived by SHA-256
          </span>
        </div>
        {error ? <p className="mt-2 text-xs text-rose-300">{error}</p> : null}
      </div>

      {session && replay ? (
        <div className="grid min-h-0 min-w-0 gap-2 overflow-auto xl:grid-rows-[auto_minmax(15rem,1fr)_auto]">
          <div className="grid gap-2 sm:grid-cols-3 xl:grid-cols-7">
            <Metric label="Demand" value={point?.demand_mw} unit="MW" />
            <Metric label="Generation (TRA)" value={point?.generation_tra_mw} unit="MW" />
            <Metric label="System spin" value={point?.spinning_reserve_mw} unit="MW" />
            <Metric label="Available (TA)" value={point?.available_capacity_ta_mw} unit="MW" />
            <Metric label="SCADA temp" value={point?.temperature_c} unit="°C" />
            <Metric label="Peak generation need" value={peakRisk} unit="%" />
            <Metric
              label="Accuracy MAE"
              value={session.accuracy.mae_mw}
              unit="MW"
              fallback={session.accuracy.status}
            />
          </div>

          <ReplayLoadChart
            replay={replay}
            compact
            boundaryTimestamp={boundary}
            eyebrow="Imported SCADA Forecast"
            heading="Observed demand, frozen-model outlook, and generation (TRA)"
            metadata={`${session.model.model_version ?? "Model unavailable"} · ${session.evaluation?.label ?? "Imported snapshot"} · ${session.weather.applied_to_model ? "weighted weather applied" : "SCADA-only features"}`}
            generationLabel="Generation (TRA)"
          />

          <div className="grid min-w-0 gap-3 xl:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)_minmax(0,1fr)]">
            <Panel title="Forecast accuracy">
              <div className="grid grid-cols-3 gap-2">
                <SmallMetric label="MAE" value={formatMetric(session.accuracy.mae_mw, " MW")} />
                <SmallMetric label="RMSE" value={formatMetric(session.accuracy.rmse_mw, " MW")} />
                <SmallMetric label="MAPE" value={formatMetric(session.accuracy.mape_percent, "%")} />
              </div>
              <p className="mt-2 text-xs leading-relaxed text-slate-400">
                {session.accuracy.message}
              </p>
              {session.accuracy.points.length ? (
                <div className="mt-2 grid grid-cols-3 gap-1 sm:grid-cols-6">
                  {session.accuracy.points.map((item) => (
                    <div key={item.horizon_hours} className="rounded-md bg-slate-950/70 p-2 text-center">
                      <p className="text-[11px] uppercase text-slate-400">+{item.horizon_hours}h</p>
                      <p className="text-xs font-semibold text-white">
                        {item.error_mw >= 0 ? "+" : ""}{item.error_mw.toFixed(1)} MW
                      </p>
                    </div>
                  ))}
                </div>
              ) : null}
            </Panel>

            <Panel title="Run provenance">
              <Row label="Mode" value={session.evaluation?.label ?? "Legacy session"} />
              <Row label="Source" value={session.source.source_filename} />
              <Row label="Available through" value={formatTime(session.source.latest_valid_timestamp)} />
              <Row label="Forecast issued at" value={formatTime(boundary)} />
              <Row
                label="Weather"
                value={
                  session.weather.applied_to_model
                    ? "Applied · time aligned"
                    : session.weather.requested
                      ? `Not applied · ${humanize(session.weather.alignment_status)}`
                      : "Disabled"
                }
              />
              <Row
                label="Accepted rows"
                value={`${session.source.cleaned_record_count}/${session.source.raw_record_count}`}
              />
            </Panel>

            <Panel title="Model reasoning">
              <ul className="space-y-1.5 text-xs leading-relaxed text-slate-300">
                <li className="rounded-md bg-slate-950/60 px-2.5 py-2">
                  Frozen October–May model; no fitting or scaler changes occurred.
                </li>
                <li className="rounded-md bg-slate-950/60 px-2.5 py-2">
                  Demand lags, moving averages, rates, SCADA temperature, TRA, TA,
                  and system spin are built only from rows available at issue time.
                </li>
                <li className="rounded-md bg-slate-950/60 px-2.5 py-2">
                  {session.weather.applied_to_model
                    ? `${session.weather.aggregation_label ?? "Weighted Trinidad weather"} contributes humidity, rain, cloud, wind, and forecast conditions.`
                    : "Weather was not admitted to this issue; frozen missing-value handling was used."}
                </li>
                <li className="rounded-md bg-slate-950/60 px-2.5 py-2">
                  {activeForecasts.length
                    ? `${activeForecasts.length} direct hourly horizons were issued.`
                    : "No released-model forecast was available; values are reference-only."}
                </li>
              </ul>
            </Panel>
          </div>
        </div>
      ) : (
        <div className="flex min-h-0 items-center justify-center rounded-xl border border-slate-800 bg-slate-900/50 p-8 text-center">
          <div>
            <p className="font-semibold text-slate-200">
              {busy ? "Loading SCADA test bench..." : "No imported test session"}
            </p>
            <p className="mt-2 text-sm text-slate-400">
              Choose a trend-export file to test the frozen load model.
            </p>
          </div>
        </div>
      )}
    </section>
  );
}

function buildExperimentReplay(session: LiveScadaTestSession): ReplayDashboard {
  const boundary = new Date(
    session.evaluation?.inference_boundary ??
      session.source.latest_valid_timestamp ??
      session.created_at,
  ).getTime();
  const start = boundary - 17 * 60 * 60 * 1000;
  const end = boundary + 6 * 60 * 60 * 1000;
  const observed = session.source.hourly_series.filter((point) => {
    const timestamp = new Date(point.timestamp).getTime();
    return timestamp >= start && timestamp <= end;
  });
  const forecastSource =
    session.forecasts.length ? session.forecasts : session.reference_forecasts;
  const forecastByTime = new Map(
    forecastSource.map((point) => [
      new Date(point.forecast_timestamp).getTime(),
      point,
    ]),
  );
  const observedByTime = new Map(
    observed.map((point) => [new Date(point.timestamp).getTime(), point]),
  );
  const timestamps = Array.from(
    new Set([...observedByTime.keys(), ...forecastByTime.keys()]),
  ).sort((left, right) => left - right);
  const issueDemand =
    session.inference_snapshot?.demand_mw ??
    observed.at(-1)?.demand_mw ??
    0;
  const observedDemands = observed.flatMap((point) =>
    point.demand_mw == null ? [] : [point.demand_mw],
  );
  const observedAverage =
    observedDemands.length > 0
      ? observedDemands.reduce((sum, value) => sum + value, 0) /
        observedDemands.length
      : issueDemand;
  const weatherForecastByTime = new Map(
    session.weather.forecast.flatMap((item) => {
      const raw = item.forecast_timestamp ?? item.timestamp;
      if (typeof raw !== "string") return [];
      const timestamp = new Date(raw).getTime();
      return Number.isFinite(timestamp) ? [[timestamp, item] as const] : [];
    }),
  );

  const loadPoints: LoadForecastPoint[] = timestamps.map((timestamp) => {
    const actual = observedByTime.get(timestamp);
    const forecast = forecastByTime.get(timestamp);
    const forecastWeather = weatherForecastByTime.get(timestamp);
    return {
      timestamp: new Date(timestamp).toISOString(),
      forecast_demand_mw:
        forecast?.forecast_demand_mw ?? actual?.demand_mw ?? issueDemand,
      historical_average_mw: observedAverage,
      actual_demand_mw: actual?.demand_mw ?? null,
      actual_temperature_c: actual?.temperature_c ?? null,
      forecast_temperature_c: numberValue(
        forecastWeather?.temperature_c,
      ),
      uncertainty_mw: forecast?.uncertainty_mw ?? 0,
      weather_impact_mw: 0,
      weather_confidence: session.weather.applied_to_model ? 1 : 0,
      weather_source_count: session.weather.provider_names.length,
    };
  });
  const operationalHistory: OperationalTrendPoint[] = observed.map((item) => ({
    timestamp: item.timestamp,
    demand_mw: item.demand_mw ?? 0,
    generation_mw: item.generation_tra_mw ?? 0,
    spinning_reserve_mw: item.spinning_reserve_mw ?? 0,
    available_capacity_mw: item.available_capacity_ta_mw ?? 0,
    reserve_margin_percent:
      item.demand_mw && item.available_capacity_ta_mw
        ? ((item.available_capacity_ta_mw - item.demand_mw) / item.demand_mw) *
          100
        : 0,
    temperature_c: item.temperature_c ?? 0,
    rainfall_mm_hr: 0,
    data_phase: "REPLAY_REVEALED",
  }));
  const peak = Math.max(
    issueDemand,
    ...forecastSource.map((point) => point.forecast_demand_mw),
  );
  return {
    status: {
      mode: "live_read_only",
      dataset_label: session.evaluation?.label ?? "Imported SCADA snapshot",
      dataset_start: session.source.available_start ?? session.created_at,
      dataset_end: session.source.available_end ?? session.created_at,
      replay_start: session.source.available_start ?? session.created_at,
      replay_end: session.source.available_end ?? session.created_at,
      cursor_at:
        session.evaluation?.inference_boundary ??
        session.source.latest_valid_timestamp ??
        session.created_at,
      is_playing: false,
      step_minutes: 60,
      speed_multiplier: 0,
      progress_percent: 100,
      revealed_records: observed.length,
      total_replay_records: session.source.hourly_series.length,
      source: session.source.source_filename,
      clock_aligned: true,
    },
    operational_history: operationalHistory,
    full_day_load_forecast: loadPoints,
    monthly_history: [],
    summary: {
      historical_months: 0,
      historical_record_count: session.source.cleaned_record_count,
      historical_average_demand_mw: observedAverage,
      historical_peak_demand_mw: Math.max(0, ...observedDemands),
      replay_month_label: "Imported snapshot",
      current_day_peak_forecast_mw: peak,
      forecast_model:
        session.model.model_name ?? "Persistence reference",
      forecast_mode: session.evaluation?.label ?? "Imported snapshot",
      forecast_mae_mw:
        session.accuracy.mae_mw ??
        forecastSource[0]?.validation_mae_mw ??
        0,
      baseline_mae_mw: 0,
      residual_std_mw:
        forecastSource[0]?.validation_residual_std_mw ??
        forecastSource[0]?.uncertainty_mw ??
        0,
      training_rows: session.model.training_row_count ?? 0,
      forecast_trained_through: session.model.training_end_at ?? null,
      weather_features: session.weather.applied_to_model
        ? ["weighted Trinidad weather"]
        : [],
    },
  };
}

function Panel({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="min-w-0 rounded-xl border border-slate-800 bg-slate-900/65 p-3">
      <h3 className="mb-2 text-[11px] font-bold uppercase tracking-[0.18em] text-cyan-300">
        {title}
      </h3>
      {children}
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="grid grid-cols-[7rem_minmax(0,1fr)] gap-2 border-b border-slate-800 py-1.5 text-xs last:border-0">
      <span className="text-slate-400">{label}</span>
      <span className="min-w-0 break-words text-right text-slate-200">{value}</span>
    </div>
  );
}

function Metric({
  label,
  value,
  unit,
  fallback = "Unavailable",
}: {
  label: string;
  value?: number | null;
  unit: string;
  fallback?: string;
}) {
  return (
    <div className="min-w-0 rounded-xl border border-slate-800 bg-slate-900/70 p-2.5 text-center">
      <p className="text-[11px] uppercase tracking-wider text-slate-400">{label}</p>
      <p className="mt-1 truncate text-base font-semibold text-white">
        {value == null ? fallback : `${value.toFixed(1)} ${unit}`}
      </p>
    </div>
  );
}

function SmallMetric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-slate-800 bg-slate-950/65 p-2 text-center">
      <p className="text-[11px] uppercase tracking-wider text-slate-400">{label}</p>
      <p className="mt-1 text-sm font-semibold text-white">{value}</p>
    </div>
  );
}

function Badge({
  text,
  tone,
}: {
  text: string;
  tone: "amber" | "cyan";
}) {
  const classes =
    tone === "amber"
      ? "border-amber-400/35 bg-amber-500/10 text-amber-200"
      : "border-cyan-400/30 bg-cyan-500/10 text-cyan-100";
  return (
    <span className={`rounded-full border px-2 py-0.5 text-[11px] font-bold uppercase ${classes}`}>
      {text}
    </span>
  );
}

function ModeButton({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`rounded-md px-3 py-1.5 text-[11px] font-semibold ${
        active
          ? "bg-cyan-500/20 text-cyan-50 shadow-inner shadow-cyan-400/10"
          : "text-slate-400 hover:bg-slate-800 hover:text-slate-100"
      }`}
    >
      {children}
    </button>
  );
}

function formatTime(value?: string | null): string {
  if (!value) return "Unavailable";
  return new Intl.DateTimeFormat("en-TT", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "America/Port_of_Spain",
  }).format(new Date(value));
}

function formatMetric(value: number | null | undefined, suffix: string): string {
  return value == null ? "Pending" : `${value.toFixed(1)}${suffix}`;
}

function humanize(value: string): string {
  return value.toLowerCase().replace(/_/g, " ");
}

function numberValue(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}
