import { useMemo, useState } from "react";
import {
  CategoryScale,
  Chart as ChartJS,
  Filler,
  LinearScale,
  LineElement,
  type Plugin,
  PointElement,
  Tooltip,
} from "chart.js";
import { Line } from "react-chartjs-2";

import type { ReplayDashboard } from "../types/dashboard";

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Filler, Tooltip);

const DEFAULT_SCALE_MIN_MW = 700;
const DEFAULT_SCALE_MAX_MW = 1500;
const SCALE_STEP_MW = 100;
const SCALE_PADDING_RATIO = 0.06;
const TEMPERATURE_LINE_COLOR = "#fb7185";
type LoadChartSeries =
  | "range"
  | "forecast"
  | "priorForecast"
  | "historical"
  | "actual"
  | "generation"
  | "temperature";

export default function ReplayLoadChart({
  replay,
  theme = "dark",
  compact = false,
  boundaryTimestamp = null,
  eyebrow = "Full-Day Load Forecast",
  heading,
  metadata,
  generationLabel,
}: {
  replay: ReplayDashboard;
  theme?: "dark" | "light";
  compact?: boolean;
  boundaryTimestamp?: string | null;
  eyebrow?: string;
  heading?: string;
  metadata?: string;
  generationLabel?: string;
}) {
  const [seriesVisible, setSeriesVisible] = useState<Record<LoadChartSeries, boolean>>({
    range: true,
    forecast: true,
    priorForecast: true,
    historical: true,
    actual: true,
    generation: true,
    temperature: true,
  });
  const text = theme === "light" ? "#334155" : "#cbd5e1";
  const grid = theme === "light" ? "rgba(71,85,105,.16)" : "rgba(148,163,184,.12)";
  const points = replay.full_day_load_forecast;
  const usesTraGeneration =
    generationLabel != null || replay.status.mode === "historical_replay";
  const generationSeriesLabel =
    generationLabel ??
    (usesTraGeneration ? "Generation (TRA)" : "Revealed generation");
  const {
    revealedGeneration,
    revealedSystemSpin,
    observedTemperature,
    forecastTemperature,
  } = useMemo(() => {
    const operationsByTimestamp = new Map(
      replay.operational_history.map((point) => [
        new Date(point.timestamp).getTime(),
        point,
      ]),
    );
    const observed = points.map(
      (point) =>
        point.actual_temperature_c ??
        operationsByTimestamp.get(new Date(point.timestamp).getTime())
          ?.temperature_c ??
        null,
    );
    const predicted = points.map(
      (point) => point.forecast_temperature_c ?? null,
    );
    const firstForecastIndex = predicted.findIndex((value) => value !== null);
    if (
      firstForecastIndex > 0 &&
      observed[firstForecastIndex - 1] !== null
    ) {
      predicted[firstForecastIndex - 1] = observed[firstForecastIndex - 1];
    }

    return {
      revealedGeneration: points.map(
        (point) =>
          operationsByTimestamp.get(new Date(point.timestamp).getTime())
            ?.generation_mw ?? null,
      ),
      revealedSystemSpin: points.map(
        (point) =>
          operationsByTimestamp.get(new Date(point.timestamp).getTime())
            ?.spinning_reserve_mw ?? null,
      ),
      observedTemperature: observed,
      forecastTemperature: predicted,
    };
  }, [points, replay.operational_history]);
  const hasRevealedGeneration = revealedGeneration.some(
    (value) => value !== null,
  );
  const hasTemperatureSeries =
    observedTemperature.some((value) => value !== null) ||
    forecastTemperature.some((value) => value !== null);
  const presentBoundaryIndex = useMemo(() => {
    if (boundaryTimestamp) {
      const boundary = new Date(boundaryTimestamp).getTime();
      let matched = -1;
      points.forEach((point, index) => {
        if (new Date(point.timestamp).getTime() <= boundary) {
          matched = index;
        }
      });
      return matched;
    }
    for (let index = points.length - 1; index >= 0; index -= 1) {
      if (points[index]?.actual_demand_mw != null) {
        return index;
      }
    }
    return -1;
  }, [boundaryTimestamp, points]);
  const {
    forwardForecast,
    forwardLowerBound,
    forwardUpperBound,
    priorHourForecast,
  } = useMemo(() => {
    const startsAt = presentBoundaryIndex >= 0 ? presentBoundaryIndex : 0;
    return {
      forwardForecast: points.map((point, index) => {
        if (index < startsAt) {
          return null;
        }
        if (index === startsAt && point.actual_demand_mw != null) {
          return point.actual_demand_mw;
        }
        return point.forecast_demand_mw;
      }),
      forwardLowerBound: points.map((point, index) => {
        if (index < startsAt) {
          return null;
        }
        if (index === startsAt && point.actual_demand_mw != null) {
          return point.actual_demand_mw;
        }
        return point.forecast_demand_mw - point.uncertainty_mw;
      }),
      forwardUpperBound: points.map((point, index) => {
        if (index < startsAt) {
          return null;
        }
        if (index === startsAt && point.actual_demand_mw != null) {
          return point.actual_demand_mw;
        }
        return point.forecast_demand_mw + point.uncertainty_mw;
      }),
      priorHourForecast: points.map((point) =>
        point.actual_demand_mw != null
          ? point.prior_hour_forecast_mw ?? null
          : null,
      ),
    };
  }, [points, presentBoundaryIndex]);
  const priorHourMae = useMemo(() => {
    const absoluteErrors = points.flatMap((point) =>
      point.actual_demand_mw != null &&
      point.prior_hour_forecast_mw != null
        ? [
            Math.abs(
              point.prior_hour_forecast_mw - point.actual_demand_mw,
            ),
          ]
        : [],
    );
    if (absoluteErrors.length === 0) {
      return null;
    }
    return (
      absoluteErrors.reduce((total, value) => total + value, 0) /
      absoluteErrors.length
    );
  }, [points]);
  const presentBoundaryPlugin = useMemo<Plugin<"line">>(
    () => ({
      id: "wgdss-present-boundary",
      afterDatasetsDraw(chart) {
        if (
          presentBoundaryIndex < 0 ||
          presentBoundaryIndex >= points.length - 1
        ) {
          return;
        }
        const xScale = chart.scales.x;
        const chartArea = chart.chartArea;
        if (!xScale || !chartArea) {
          return;
        }
        const currentX = xScale.getPixelForValue(presentBoundaryIndex);
        const nextX = xScale.getPixelForValue(presentBoundaryIndex + 1);
        const boundaryX = (currentX + nextX) / 2;
        const context = chart.ctx;

        context.save();
        context.setLineDash([5, 4]);
        context.strokeStyle =
          theme === "light" ? "rgba(8,145,178,.8)" : "rgba(103,232,249,.8)";
        context.lineWidth = 1;
        context.beginPath();
        context.moveTo(boundaryX, chartArea.top);
        context.lineTo(boundaryX, chartArea.bottom);
        context.stroke();
        context.setLineDash([]);

        const label = "PRESENT  |  FORECAST";
        context.font = "600 9px Inter, ui-sans-serif, system-ui";
        const labelWidth = context.measureText(label).width + 12;
        const labelX = Math.min(
          Math.max(boundaryX - labelWidth / 2, chartArea.left + 2),
          chartArea.right - labelWidth - 2,
        );
        context.fillStyle =
          theme === "light" ? "rgba(241,245,249,.96)" : "rgba(2,6,23,.92)";
        context.fillRect(labelX, chartArea.top + 4, labelWidth, 18);
        context.fillStyle = theme === "light" ? "#0e7490" : "#a5f3fc";
        context.textAlign = "center";
        context.textBaseline = "middle";
        context.fillText(
          label,
          labelX + labelWidth / 2,
          chartArea.top + 13,
        );
        context.restore();
      },
    }),
    [points.length, presentBoundaryIndex, theme],
  );
  const yAxisBounds = useMemo(
    () =>
      getChartBounds([
        ...forwardLowerBound,
        ...forwardUpperBound,
        ...priorHourForecast,
        ...points.flatMap((point) => [
          point.historical_average_mw,
          point.actual_demand_mw,
        ]),
        ...revealedGeneration,
      ]),
    [
      forwardLowerBound,
      forwardUpperBound,
      priorHourForecast,
      points,
      revealedGeneration,
    ],
  );
  const temperatureAxisBounds = useMemo(
    () =>
      getTemperatureBounds([
        ...observedTemperature,
        ...forecastTemperature,
      ]),
    [forecastTemperature, observedTemperature],
  );

  const data = useMemo(() => {
    return {
      labels: points.map((point) => formatHour(point.timestamp)),
      datasets: [
        {
          label: "Forecast lower bound",
          data: forwardLowerBound,
          borderColor: "rgba(34,211,238,.2)",
          backgroundColor: "rgba(34,211,238,.08)",
          borderWidth: 0.8,
          pointRadius: 0,
          tension: 0.3,
          yAxisID: "y",
          hidden: !seriesVisible.range,
        },
        {
          label: "Forecast uncertainty",
          data: forwardUpperBound,
          borderColor: "rgba(34,211,238,.2)",
          backgroundColor: "rgba(34,211,238,.08)",
          fill: "-1",
          borderWidth: 0.8,
          pointRadius: 0,
          tension: 0.3,
          yAxisID: "y",
          hidden: !seriesVisible.range,
        },
        {
          label: "Forward forecast demand",
          data: forwardForecast,
          borderColor: "#22d3ee",
          backgroundColor: "rgba(34,211,238,.10)",
          fill: true,
          borderWidth: 2,
          pointRadius: compact ? 0 : 1.8,
          pointHoverRadius: 5,
          pointHitRadius: 14,
          tension: 0.3,
          yAxisID: "y",
          hidden: !seriesVisible.forecast,
        },
        {
          label: "Previous-hour forecast",
          data: priorHourForecast,
          borderColor: "#38bdf8",
          backgroundColor: "transparent",
          borderDash: [4, 3],
          borderWidth: 1.6,
          pointRadius: compact ? 0 : 1.4,
          pointHoverRadius: 5,
          pointHitRadius: 14,
          spanGaps: false,
          tension: 0.3,
          yAxisID: "y",
          hidden: !seriesVisible.priorForecast,
        },
        {
          label: "Historical hourly average",
          data: points.map((point) => point.historical_average_mw),
          borderColor: "#64748b",
          borderDash: [5, 4],
          borderWidth: 1.5,
          pointRadius: 0,
          pointHoverRadius: 4,
          pointHitRadius: 14,
          tension: 0.3,
          yAxisID: "y",
          hidden: !seriesVisible.historical,
        },
        {
          label: "Revealed actual",
          data: points.map((point) => point.actual_demand_mw ?? null),
          borderColor: "#34d399",
          backgroundColor: "#34d399",
          borderWidth: 2.5,
          pointRadius: 2,
          pointHoverRadius: 5,
          pointHitRadius: 14,
          spanGaps: false,
          tension: 0.2,
          yAxisID: "y",
          hidden: !seriesVisible.actual,
        },
        ...(hasRevealedGeneration
          ? [
              {
                label: generationSeriesLabel,
                data: revealedGeneration,
                borderColor: "#fbbf24",
                backgroundColor: "#fbbf24",
                borderWidth: 2.2,
                borderDash: [7, 4],
                pointRadius: compact ? 0 : 2,
                pointHoverRadius: 5,
                pointHitRadius: 14,
                spanGaps: false,
                tension: 0.2,
                yAxisID: "y",
                hidden: !seriesVisible.generation,
              },
            ]
          : []),
        ...(hasTemperatureSeries
          ? [
              {
                label: "Observed temperature",
                data: observedTemperature,
                borderColor: TEMPERATURE_LINE_COLOR,
                backgroundColor: TEMPERATURE_LINE_COLOR,
                borderWidth: 1.8,
                pointRadius: compact ? 0 : 1.6,
                pointHoverRadius: 4,
                pointHitRadius: 12,
                spanGaps: false,
                tension: 0.28,
                yAxisID: "temperature",
                hidden: !seriesVisible.temperature,
              },
              {
                label: "Forecast temperature",
                data: forecastTemperature,
                borderColor: TEMPERATURE_LINE_COLOR,
                backgroundColor: TEMPERATURE_LINE_COLOR,
                borderWidth: 1.8,
                borderDash: [6, 4],
                pointRadius: compact ? 0 : 1.6,
                pointHoverRadius: 4,
                pointHitRadius: 12,
                spanGaps: false,
                tension: 0.28,
                yAxisID: "temperature",
                hidden: !seriesVisible.temperature,
              },
            ]
          : []),
      ],
    };
  }, [
    compact,
    forwardForecast,
    forwardLowerBound,
    forwardUpperBound,
    forecastTemperature,
    generationSeriesLabel,
    hasRevealedGeneration,
    hasTemperatureSeries,
    observedTemperature,
    priorHourForecast,
    points,
    revealedGeneration,
    seriesVisible,
  ]);

  return (
    <section className="grid h-full min-h-0 w-full min-w-0 grid-rows-[auto_auto_minmax(0,1fr)] overflow-hidden rounded-2xl border border-cyan-500/15 bg-slate-900/80 p-2.5 shadow-[0_0_34px_rgba(8,145,178,0.08)]">
      <div className="flex min-w-0 items-start justify-between gap-3">
        <div className="min-w-0">
          {eyebrow ? (
            <p className="text-xs font-semibold uppercase tracking-[0.2em] text-cyan-300">{eyebrow}</p>
          ) : null}
          <h2 className={`${eyebrow ? "mt-0.5" : ""} text-sm font-semibold text-white`}>
            {heading ??
              (usesTraGeneration
              ? "Observed demand, previous-hour forecast, forward outlook, and TRA"
              : "Observed demand, previous-hour forecast, and forward outlook")}
          </h2>
          <p className="mt-0.5 break-words text-[11px] leading-tight text-slate-400">
            {metadata ??
              `${replay.summary.forecast_model} · validation MAE ${replay.summary.forecast_mae_mw.toFixed(1)} MW · ${replay.summary.training_rows} prior rows${
                replay.summary.forecast_trained_through
                  ? ` · data through ${formatHour(replay.summary.forecast_trained_through)}`
                  : ""
              }`}
          </p>
        </div>
        <div className="flex shrink-0 flex-wrap justify-end gap-1">
          {presentBoundaryIndex >= 0 ? (
            <span className="whitespace-nowrap rounded-full border border-emerald-500/25 bg-emerald-500/10 px-2 py-1 text-[11px] font-semibold text-emerald-100">
              Observed through {formatHour(points[presentBoundaryIndex].timestamp)}
            </span>
          ) : null}
          {priorHourMae != null ? (
            <span className="whitespace-nowrap rounded-full border border-sky-500/25 bg-sky-500/10 px-2 py-1 text-[11px] font-semibold text-sky-100">
              Elapsed +1h MAE {priorHourMae.toFixed(1)} MW
            </span>
          ) : null}
          <span className="whitespace-nowrap rounded-full border border-cyan-500/25 bg-cyan-500/10 px-2 py-1 text-[11px] font-semibold text-cyan-100">
            Forecast peak {replay.summary.current_day_peak_forecast_mw.toFixed(0)} MW
          </span>
        </div>
      </div>
      <ChartKey
        compact={compact}
        generationLabel={generationSeriesLabel}
        showGeneration={hasRevealedGeneration}
        showTemperature={hasTemperatureSeries}
        visible={seriesVisible}
        onToggle={(series) =>
          setSeriesVisible((current) => ({
            ...current,
            [series]: !current[series],
          }))
        }
      />
      <div
        className={`relative mt-1.5 h-full min-w-0 cursor-crosshair overflow-hidden ${
          compact ? "min-h-0" : "min-h-[16rem] xl:min-h-0"
        }`}
      >
        <Line
          aria-label="Full-day demand forecast chart"
          role="img"
          className="!h-full !w-full"
          style={{ width: "100%", height: "100%" }}
          data={data}
          plugins={[presentBoundaryPlugin]}
          options={{
            responsive: true,
            maintainAspectRatio: false,
            resizeDelay: 80,
            animation: false,
            normalized: true,
            layout: {
              padding: { top: 4, right: 8, bottom: 0, left: 2 },
            },
            interaction: { mode: "index", intersect: false, axis: "x" },
            hover: { mode: "index", intersect: false },
            plugins: {
              legend: {
                display: false,
              },
              tooltip: {
                enabled: true,
                mode: "index",
                intersect: false,
                position: "nearest",
                backgroundColor: theme === "light" ? "rgba(255,255,255,.98)" : "rgba(2,6,23,.97)",
                titleColor: theme === "light" ? "#0f172a" : "#f8fafc",
                bodyColor: theme === "light" ? "#334155" : "#e2e8f0",
                borderColor: theme === "light" ? "rgba(8,145,178,.35)" : "rgba(34,211,238,.35)",
                borderWidth: 1,
                cornerRadius: 8,
                padding: 12,
                caretPadding: 8,
                titleMarginBottom: 8,
                bodySpacing: 5,
                displayColors: true,
                boxWidth: 10,
                boxHeight: 10,
                filter: (context) =>
                  context.dataset.label !== "Forecast lower bound" &&
                  context.dataset.label !== "Forecast uncertainty",
                callbacks: {
                  title: (items) => {
                    const point = points[items[0]?.dataIndex ?? 0];
                    return point ? formatTooltipTimestamp(point.timestamp) : "";
                  },
                  label: (context) => {
                    const labels: Record<string, string> = {
                      "Forward forecast demand": "Forward forecast demand",
                      "Previous-hour forecast": "Previous-hour forecast",
                      "Historical hourly average": "Historical average",
                      "Revealed actual": "Actual demand",
                      "Revealed generation": "Generation output",
                      "Generation (TRA)": "Generation (TRA)",
                      "Observed temperature": "Observed temperature",
                      "Forecast temperature": "Forecast temperature",
                    };
                    const label = labels[context.dataset.label ?? ""] ?? context.dataset.label;
                    if (
                      context.dataset.label === "Observed temperature" ||
                      context.dataset.label === "Forecast temperature"
                    ) {
                      return `${label}: ${Number(context.raw).toFixed(1)}°C`;
                    }
                    return `${label}: ${formatMegawatts(Number(context.raw))}`;
                  },
                  afterLabel: (context) => {
                    if (context.dataset.label === "Previous-hour forecast") {
                      const point = points[context.dataIndex];
                      if (!point || point.prior_hour_forecast_mw == null) {
                        return [];
                      }
                      const details = point.prior_hour_forecast_issued_at
                        ? [
                            `Issued at ${formatTooltipTimestamp(point.prior_hour_forecast_issued_at)}`,
                          ]
                        : [];
                      if (point.actual_demand_mw != null) {
                        details.push(
                          `Error vs actual: ${formatSignedMegawatts(
                            point.prior_hour_forecast_mw -
                              point.actual_demand_mw,
                            1,
                          )}`,
                        );
                      }
                      if (point.prior_hour_forecast_model) {
                        details.push(
                          `Model: ${point.prior_hour_forecast_model}`,
                        );
                      }
                      details.push(
                        point.prior_hour_forecast_source ===
                          "STORED_ISSUED_FORECAST"
                          ? "Stored forecast issued before observation"
                          : "Cutoff-safe reconstruction with frozen model",
                      );
                      return details;
                    }
                    if (context.dataset.label !== "Forward forecast demand") {
                      return [];
                    }
                    const point = points[context.dataIndex];
                    if (!point) {
                      return [];
                    }
                    if (
                      context.dataIndex === presentBoundaryIndex &&
                      point.actual_demand_mw != null
                    ) {
                      return ["Forecast origin: latest observed demand"];
                    }
                    return [
                      `90% forecast range: ${formatMegawatts(point.forecast_demand_mw - point.uncertainty_mw)} to ${formatMegawatts(point.forecast_demand_mw + point.uncertainty_mw)}`,
                    ];
                  },
                  afterBody: (items) => {
                    const index = items[0]?.dataIndex ?? 0;
                    const point = points[index];
                    if (!point) {
                      return [];
                    }

                    const generation = revealedGeneration[index];
                    const systemSpin = revealedSystemSpin[index];
                    const comparisonDemand = point.actual_demand_mw ?? point.forecast_demand_mw;
                    const details = [
                      "",
                      `Weather adjustment: ${formatSignedMegawatts(point.weather_impact_mw, 1)}`,
                      `Weather confidence: ${(point.weather_confidence * 100).toFixed(0)}% - ${formatSourceCount(point.weather_source_count)}`,
                    ];
                    if (generation !== null) {
                      const rawGap = generation - comparisonDemand;
                      details.push(
                        `${usesTraGeneration ? "TRA-demand gap" : "Generation balance"}: ${formatSignedMegawatts(rawGap)}`,
                      );
                      if (systemSpin !== null) {
                        details.push(
                          `System spin (corrected): ${formatMegawatts(systemSpin)}`,
                          `Spin adjustment: ${formatSignedMegawatts(systemSpin - rawGap)}`,
                        );
                      }
                    }
                    return details;
                  },
                },
              },
            },
            scales: {
              x: {
                offset: true,
                ticks: {
                  autoSkip: true,
                  autoSkipPadding: 10,
                  color: text,
                  maxRotation: 0,
                  maxTicksLimit: compact ? 10 : 12,
                  minRotation: 0,
                  padding: 5,
                  font: { size: compact ? 8 : 9 },
                },
                grid: { color: grid },
              },
              y: {
                min: yAxisBounds.min,
                max: yAxisBounds.max,
                ticks: {
                  autoSkip: true,
                  color: text,
                  maxTicksLimit: 10,
                  padding: 5,
                  stepSize: SCALE_STEP_MW,
                  callback: (value) => `${value} MW`,
                  font: { size: compact ? 8 : 9 },
                },
                grid: { color: grid },
              },
              temperature: {
                position: "right",
                min: temperatureAxisBounds.min,
                max: temperatureAxisBounds.max,
                ticks: {
                  autoSkip: true,
                  color: TEMPERATURE_LINE_COLOR,
                  maxTicksLimit: compact ? 5 : 7,
                  padding: 5,
                  callback: (value) => `${value}°C`,
                  font: { size: compact ? 8 : 9 },
                },
                grid: { drawOnChartArea: false },
                title: {
                  display: !compact,
                  text: "Temperature",
                  color: TEMPERATURE_LINE_COLOR,
                  font: { size: 9, weight: "normal" },
                },
              },
            },
          }}
        />
      </div>
    </section>
  );
}

function ChartKey({
  compact,
  generationLabel,
  showGeneration,
  showTemperature,
  visible,
  onToggle,
}: {
  compact: boolean;
  generationLabel: string;
  showGeneration: boolean;
  showTemperature: boolean;
  visible: Record<LoadChartSeries, boolean>;
  onToggle: (series: LoadChartSeries) => void;
}) {
  const columnsClass =
    showGeneration && showTemperature
      ? "sm:grid-cols-4 xl:grid-cols-7"
      : showGeneration || showTemperature
        ? "sm:grid-cols-3 xl:grid-cols-6"
        : "sm:grid-cols-5";

  return (
    <div
      aria-label="Load forecast chart key"
      className={`mt-1.5 grid w-full min-w-0 grid-cols-2 items-stretch gap-1 border-t border-slate-700/50 pt-1.5 text-[11px] font-medium text-slate-300 ${columnsClass}`}
    >
      <ChartKeyItem label={compact ? "90% range" : "90% forecast range"} variant="band" active={visible.range} onClick={() => onToggle("range")} />
      <ChartKeyItem label={compact ? "Forecast" : "Forward forecast"} variant="forecast" active={visible.forecast} onClick={() => onToggle("forecast")} />
      <ChartKeyItem label={compact ? "Previous +1h" : "Previous-hour forecast"} variant="priorForecast" active={visible.priorForecast} onClick={() => onToggle("priorForecast")} />
      <ChartKeyItem label={compact ? "Historical avg" : "Historical average"} variant="historical" active={visible.historical} onClick={() => onToggle("historical")} />
      <ChartKeyItem label={compact ? "Actual" : "Actual demand"} variant="actual" active={visible.actual} onClick={() => onToggle("actual")} />
      {showGeneration ? (
        <ChartKeyItem label={compact ? "Generation (TRA)" : generationLabel} variant="generation" active={visible.generation} onClick={() => onToggle("generation")} />
      ) : null}
      {showTemperature ? (
        <ChartKeyItem
          label={compact ? "Temperature" : "Temperature · observed / forecast"}
          variant="temperature"
          active={visible.temperature}
          onClick={() => onToggle("temperature")}
        />
      ) : null}
    </div>
  );
}

function ChartKeyItem({
  label,
  variant,
  active,
  onClick,
}: {
  label: string;
  variant:
    | "band"
    | "forecast"
    | "priorForecast"
    | "historical"
    | "actual"
    | "generation"
    | "temperature";
  active: boolean;
  onClick: () => void;
}) {
  if (variant === "temperature") {
    return (
      <button type="button" aria-pressed={active} onClick={onClick} className={`inline-flex min-w-0 items-center justify-center gap-1.5 rounded-md border px-1 py-0.5 text-center leading-tight transition ${active ? "border-slate-700 bg-slate-900/60 opacity-100" : "border-transparent opacity-45"}`}>
        <span aria-hidden="true" className="flex w-4 shrink-0 items-center">
          <span className="w-2 border-t-2 border-rose-400" />
          <span className="w-2 border-t-2 border-dashed border-rose-400" />
        </span>
        <span className="min-w-0 break-words">{label}</span>
      </button>
    );
  }

  const indicatorClass = {
    band: "h-2.5 border border-cyan-400/40 bg-cyan-400/10",
    forecast: "h-0 border-t-2 border-cyan-400",
    priorForecast: "h-0 border-t-2 border-dashed border-sky-400",
    historical: "h-0 border-t-2 border-dashed border-slate-500",
    actual: "h-0 border-t-[3px] border-emerald-400",
    generation: "h-0 border-t-[3px] border-dashed border-amber-400",
  }[variant];

  return (
    <button type="button" aria-pressed={active} onClick={onClick} className={`inline-flex min-w-0 items-center justify-center gap-1.5 rounded-md border px-1 py-0.5 text-center leading-tight transition ${active ? "border-slate-700 bg-slate-900/60 opacity-100" : "border-transparent opacity-45"}`}>
      <span aria-hidden="true" className={`w-4 shrink-0 ${indicatorClass}`} />
      <span className="min-w-0 break-words">{label}</span>
    </button>
  );
}

function getTemperatureBounds(
  values: Array<number | null | undefined>,
): { min: number; max: number } {
  const finiteValues = values.filter(
    (value): value is number => value != null && Number.isFinite(value),
  );
  if (finiteValues.length === 0) {
    return { min: 22, max: 36 };
  }

  const observedMin = Math.min(...finiteValues);
  const observedMax = Math.max(...finiteValues);
  const center = (observedMin + observedMax) / 2;
  const halfSpan = Math.max(3, (observedMax - observedMin) / 2 + 1);
  return {
    min: Math.floor(center - halfSpan),
    max: Math.ceil(center + halfSpan),
  };
}

function getChartBounds(values: Array<number | null | undefined>): { min: number; max: number } {
  const finiteValues = values.filter(
    (value): value is number => value != null && Number.isFinite(value),
  );
  if (finiteValues.length === 0) {
    return { min: DEFAULT_SCALE_MIN_MW, max: DEFAULT_SCALE_MAX_MW };
  }

  const observedMin = Math.min(...finiteValues);
  const observedMax = Math.max(...finiteValues);
  const padding = Math.max(observedMax - observedMin, SCALE_STEP_MW) * SCALE_PADDING_RATIO;
  return {
    min:
      observedMin < DEFAULT_SCALE_MIN_MW
        ? Math.max(
            0,
            Math.floor((observedMin - padding) / SCALE_STEP_MW) * SCALE_STEP_MW,
          )
        : DEFAULT_SCALE_MIN_MW,
    max:
      observedMax > DEFAULT_SCALE_MAX_MW
        ? Math.ceil((observedMax + padding) / SCALE_STEP_MW) * SCALE_STEP_MW
        : DEFAULT_SCALE_MAX_MW,
  };
}

function formatHour(value: string): string {
  return new Intl.DateTimeFormat("en-TT", {
    hour: "numeric",
    hour12: true,
    timeZone: "America/Port_of_Spain",
  }).format(new Date(value));
}

function formatTooltipTimestamp(value: string): string {
  return new Intl.DateTimeFormat("en-TT", {
    weekday: "short",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
    timeZone: "America/Port_of_Spain",
    timeZoneName: "short",
  }).format(new Date(value));
}

function formatMegawatts(value: number): string {
  return `${Math.round(value).toLocaleString("en-TT")} MW`;
}

function formatSignedMegawatts(value: number, fractionDigits = 0): string {
  const precision = 10 ** fractionDigits;
  const rounded = Math.round(value * precision) / precision;
  const normalized = Object.is(rounded, -0) ? 0 : rounded;
  return `${normalized >= 0 ? "+" : ""}${normalized.toLocaleString("en-TT", {
    minimumFractionDigits: fractionDigits,
    maximumFractionDigits: fractionDigits,
  })} MW`;
}

function formatSourceCount(count: number): string {
  return `${count} ${count === 1 ? "source" : "sources"}`;
}
