import { useMemo, useState } from "react";
import {
  Chart as ChartJS,
  Filler,
  LinearScale,
  LineElement,
  PointElement,
  Tooltip,
  type ChartOptions,
  type Plugin,
} from "chart.js";
import { Line } from "react-chartjs-2";

import { HOUR_MS, clock, dayStart, dayKey, shortDay } from "../lib/time";
import { mw } from "../lib/words";
import { useTheme } from "../lib/theme";

ChartJS.register(LinearScale, PointElement, LineElement, Tooltip, Filler);

export interface ChartHour {
  hour: string;
  expected_mw: number;
  lower_mw: number;
  upper_mw: number;
  /** Highest demand that still leaves the reserve target. */
  limit_mw?: number | null;
  planned_limit_mw?: number | null;
}

interface Props {
  actual: { at: string; value: number }[];
  hours: ChartHour[];
  from: number;
  to: number;
  /** A line across the chart at this moment. */
  marker?: { at: number; label: string };
  label: string;
}

type XY = { x: number; y: number };
const HALF = HOUR_MS / 2;
// A gap in the readings stays a gap on the chart.
const GAP_MS = 1.6 * HOUR_MS;

function withGaps(points: XY[], gap: number): XY[] {
  return points.flatMap((point, index) =>
    index && point.x - points[index - 1].x > gap
      ? [{ x: points[index - 1].x + 1, y: Number.NaN }, point]
      : [point],
  );
}

const steps = (hours: ChartHour[], pick: (hour: ChartHour) => number | null | undefined): XY[] =>
  hours.flatMap((hour) => {
    const value = pick(hour);
    const x = Date.parse(hour.hour);
    return value == null ? [] : [{ x, y: value }, { x: x + HOUR_MS - 1, y: value }];
  });

export default function DemandChart({ actual, hours, from, to, marker, label }: Props) {
  const theme = useTheme();
  const [table, setTable] = useState(false);
  const colours = useMemo(() => {
    const css = getComputedStyle(document.documentElement);
    const read = (name: string) => css.getPropertyValue(name).trim() || "#888888";
    return {
      demand: read("--series-1"),
      limit: read("--series-2"),
      planned: read("--series-3"),
      text: read("--text-2"),
      strong: read("--text"),
      grid: read("--line"),
      panel: read("--panel"),
    };
    // The theme decides which values the variables hold.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [theme]);

  const readings = useMemo(
    () => withGaps(actual.map((point) => ({ x: Date.parse(point.at), y: point.value })), GAP_MS),
    [actual],
  );
  const middle = (pick: (hour: ChartHour) => number) =>
    hours.map((hour) => ({ x: Date.parse(hour.hour) + HALF, y: pick(hour) }));
  const limit = steps(hours, (hour) => hour.limit_mw);
  const planned = steps(hours, (hour) =>
    hour.planned_limit_mw !== hour.limit_mw ? hour.planned_limit_mw : null,
  );

  const data = {
    datasets: [
      { label: "low", data: middle((h) => h.lower_mw), borderWidth: 0, pointRadius: 0 },
      {
        label: "high",
        data: middle((h) => h.upper_mw),
        borderWidth: 0,
        pointRadius: 0,
        fill: "-1",
        backgroundColor: `${colours.demand}2e`,
      },
      {
        label: "Forecast",
        data: middle((h) => h.expected_mw),
        borderColor: colours.demand,
        borderDash: [6, 5],
        borderWidth: 2,
        pointRadius: 0,
        tension: 0.3,
      },
      {
        label: "Demand",
        data: readings,
        borderColor: colours.demand,
        borderWidth: 2.5,
        pointRadius: 0,
        spanGaps: false,
      },
      { label: "Limit", data: limit, borderColor: colours.limit, borderWidth: 2, pointRadius: 0 },
      {
        label: "Limit with plan",
        data: planned,
        borderColor: colours.planned,
        borderWidth: 2,
        pointRadius: 0,
      },
    ],
  };

  const markerLine: Plugin<"line"> = {
    id: "marker",
    afterDatasetsDraw(chart) {
      const { ctx, chartArea, scales } = chart;
      const line = (at: number, text: string, colour: string) => {
        const x = scales.x.getPixelForValue(at);
        if (x < chartArea.left || x > chartArea.right) return;
        ctx.save();
        ctx.strokeStyle = colour;
        ctx.fillStyle = colour;
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(x, chartArea.top);
        ctx.lineTo(x, chartArea.bottom);
        ctx.stroke();
        ctx.font = "12px 'Segoe UI', system-ui, sans-serif";
        const right = x + 6 + ctx.measureText(text).width > chartArea.right;
        ctx.textAlign = right ? "right" : "left";
        ctx.fillText(text, x + (right ? -5 : 5), chartArea.top + 12);
        ctx.restore();
      };
      if (marker) line(marker.at, marker.label, colours.strong);
    },
  };

  const span = (to - from) / HOUR_MS;
  const every = span > 30 ? 6 : 3;
  const options: ChartOptions<"line"> = {
    responsive: true,
    maintainAspectRatio: false,
    animation: false,
    interaction: { mode: "x", intersect: false, axis: "x" },
    scales: {
      x: {
        type: "linear",
        min: from,
        max: to,
        grid: { color: colours.grid, drawTicks: false },
        border: { color: colours.grid },
        afterBuildTicks: (axis) => {
          const ticks = [];
          for (let at = dayStart(dayKey(from)); at <= to; at += every * HOUR_MS)
            if (at >= from) ticks.push({ value: at });
          axis.ticks = ticks;
        },
        ticks: {
          color: colours.text,
          autoSkip: true,
          maxRotation: 0,
          callback: (value) => {
            const at = Number(value);
            return at === dayStart(dayKey(at)) ? shortDay(at) : clock(at);
          },
        },
      },
      y: {
        grace: "6%",
        grid: { color: colours.grid, drawTicks: false },
        border: { display: false },
        ticks: { color: colours.text, maxTicksLimit: 6, callback: (value) => mw(Number(value)) },
        title: { display: true, text: "MW", color: colours.text },
      },
    },
    plugins: {
      tooltip: {
        backgroundColor: colours.panel,
        borderColor: colours.grid,
        borderWidth: 1,
        titleColor: colours.strong,
        bodyColor: colours.strong,
        displayColors: false,
        // One entry per series, however dense its points are.
        filter: (item, index, items) =>
          !["low"].includes(item.dataset.label ?? "") &&
          Number.isFinite(item.parsed.y) &&
          items.findIndex((other) => other.datasetIndex === item.datasetIndex) === index,
        callbacks: {
          title: (items) => (items.length ? clock(items[0].parsed.x ?? 0) : ""),
          label: (item) => {
            if (item.dataset.label === "high") {
              const hour = hours[item.dataIndex];
              return `Likely range: ${mw(hour?.lower_mw)}–${mw(hour?.upper_mw)} MW`;
            }
            return `${item.dataset.label}: ${mw(item.parsed.y)} MW`;
          },
        },
      },
    },
  };

  const keys: [string, string, string][] = [];
  if (actual.length) keys.push(["line", colours.demand, "Demand"]);
  if (hours.length)
    keys.push(
      ["dash", colours.demand, "Forecast"],
      ["band", colours.demand, "Likely range (8 in 10)"],
    );
  if (limit.length) keys.push(["line", colours.limit, "Demand limit (keeps the reserve)"]);
  if (planned.length) keys.push(["line", colours.planned, "Limit with the plan"]);

  if (!actual.length && !hours.length && !table)
    return <p className="why">Demand will be drawn here as readings arrive.</p>;
  return (
    <figure className="chart">
      <figcaption className="chart-top">
        <ul className="legend">
          {keys.map(([shape, colour, text]) => (
            <li key={text}>
              <i className={shape} style={{ color: colour }} />
              {text}
            </li>
          ))}
        </ul>
        {hours.length || table ? (
          <button type="button" className="plain" onClick={() => setTable(!table)}>
            {table ? "Show chart" : "Show as table"}
          </button>
        ) : null}
      </figcaption>
      {table ? (
        <div className="scroll chart-body">
          <table>
            <thead>
              <tr>
                <th>Hour</th>
                <th>Forecast</th>
                <th>Likely range</th>
                <th>Demand limit</th>
              </tr>
            </thead>
            <tbody>
              {hours.map((hour) => (
                <tr key={hour.hour}>
                  <td>{clock(hour.hour)}</td>
                  <td>{mw(hour.expected_mw)} MW</td>
                  <td>
                    {mw(hour.lower_mw)}–{mw(hour.upper_mw)} MW
                  </td>
                  <td>{hour.limit_mw == null ? "––" : `${mw(hour.limit_mw)} MW`}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="chart-body">
          <Line role="img" aria-label={label} data={data} options={options} plugins={[markerLine]} />
        </div>
      )}
    </figure>
  );
}
