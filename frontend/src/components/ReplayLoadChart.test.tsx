import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const { lineChartSpy } = vi.hoisted(() => ({
  lineChartSpy: vi.fn(),
}));

vi.mock("react-chartjs-2", () => ({
  Line: (props: unknown) => {
    lineChartSpy(props);
    return <div data-testid="replay-line-chart">Replay chart</div>;
  },
}));

import ReplayLoadChart from "./ReplayLoadChart";
import { replayDashboardFixture } from "../test/dashboardFixture";

describe("ReplayLoadChart", () => {
  beforeEach(() => {
    lineChartSpy.mockClear();
  });

  it("aligns revealed generation to the full-day demand timestamps", () => {
    const replay = replayDashboardFixture.replay;
    if (!replay) {
      throw new Error("Replay fixture is required");
    }

    render(
      <ReplayLoadChart
        replay={{
          ...replay,
          status: {
            ...replay.status,
            source: "Historical SCADA Replay — June 2026",
            mode: "historical_replay",
          },
          operational_history: [
            {
              timestamp: "2025-06-01T00:00:00-04:00",
              demand_mw: 795,
              generation_mw: 825,
              spinning_reserve_mw: 25,
              available_capacity_mw: 1200,
              reserve_margin_percent: 51,
              temperature_c: 25,
              rainfall_mm_hr: 0,
              data_phase: "REPLAY_REVEALED",
            },
            {
              timestamp: "2025-06-01T01:00:00-04:00",
              demand_mw: 805,
              generation_mw: 835,
              spinning_reserve_mw: 27,
              available_capacity_mw: 1200,
              reserve_margin_percent: 49,
              temperature_c: 25,
              rainfall_mm_hr: 0,
              data_phase: "REPLAY_REVEALED",
            },
          ],
        }}
      />,
    );

    const chartProps = lineChartSpy.mock.calls.at(-1)?.[0] as {
      data: { datasets: Array<{ label: string; data: Array<number | null> }> };
    };
    const generation = chartProps.data.datasets.find(
      (dataset) => dataset.label === "Generation (TRA)",
    );
    const forecast = chartProps.data.datasets.find(
      (dataset) => dataset.label === "Forward forecast demand",
    );
    const priorForecast = chartProps.data.datasets.find(
      (dataset) => dataset.label === "Previous-hour forecast",
    );

    expect(generation?.data.slice(0, 3)).toEqual([825, 835, null]);
    expect(forecast?.data.slice(0, 8)).toEqual([
      null,
      null,
      null,
      null,
      null,
      null,
      null,
      null,
    ]);
    expect(forecast?.data[8]).toBe(875);
    expect(forecast?.data[9]).toBe(890);
    expect(priorForecast?.data.slice(0, 10)).toEqual([
      798,
      808,
      818,
      828,
      838,
      848,
      858,
      868,
      878,
      null,
    ]);
    expect(screen.getByText(/Observed through 8 am/i)).toBeInTheDocument();
    expect(screen.getByText(/Elapsed \+1h MAE 3.0 MW/i)).toBeInTheDocument();
    expect(
      screen.getByText(/validation MAE/i),
    ).toBeInTheDocument();
    expect(
      screen.getByLabelText("Load forecast chart key"),
    ).toHaveTextContent(
      "90% forecast rangeForward forecastPrevious-hour forecastHistorical averageActual demandGeneration (TRA)Temperature · observed / forecast",
    );

    const observedTemperature = chartProps.data.datasets.find(
      (dataset) => dataset.label === "Observed temperature",
    );
    const forecastTemperature = chartProps.data.datasets.find(
      (dataset) => dataset.label === "Forecast temperature",
    );
    expect(observedTemperature?.data.slice(7, 10)).toEqual([27.8, 28.2, null]);
    expect(forecastTemperature?.data.slice(7, 11)).toEqual([
      null,
      28.2,
      28.6,
      28.75,
    ]);

    const options = lineChartSpy.mock.calls.at(-1)?.[0] as {
      options: {
        plugins: {
          legend: { display: boolean };
          tooltip: {
            filter: (context: { dataset: { label: string } }) => boolean;
            callbacks: {
              label: (context: {
                dataset: { label: string };
                raw: number;
              }) => string;
              afterLabel: (context: {
                dataset: { label: string };
                dataIndex: number;
              }) => string[];
              afterBody: (items: Array<{ dataIndex: number }>) => string[];
            };
          };
        };
        scales: {
          x: { offset: boolean; ticks: { maxTicksLimit: number } };
          y: {
            min: number;
            max: number;
            ticks: { stepSize: number };
          };
          temperature: {
            min: number;
            max: number;
            position: string;
          };
        };
      };
    };
    const chartPlugins = lineChartSpy.mock.calls.at(-1)?.[0] as {
      plugins: Array<{ id: string }>;
    };
    expect(chartPlugins.plugins).toEqual(
      expect.arrayContaining([
        expect.objectContaining({ id: "wgdss-present-boundary" }),
      ]),
    );
    expect(options.options.plugins.legend.display).toBe(false);
    expect(options.options.scales.x.offset).toBe(true);
    expect(options.options.scales.x.ticks.maxTicksLimit).toBe(12);
    expect(options.options.scales.y).toMatchObject({
      min: 700,
      max: 1500,
      ticks: { stepSize: 100 },
    });
    expect(options.options.scales.temperature).toMatchObject({
      position: "right",
      min: 24,
      max: 32,
    });
    expect(
      options.options.plugins.tooltip.filter({
        dataset: { label: "Forecast uncertainty" },
      }),
    ).toBe(false);
    expect(
      options.options.plugins.tooltip.callbacks.afterLabel({
        dataset: { label: "Forward forecast demand" },
        dataIndex: 9,
      }),
    ).toEqual(["90% forecast range: 870 MW to 910 MW"]);
    expect(
      options.options.plugins.tooltip.callbacks.afterLabel({
        dataset: { label: "Forward forecast demand" },
        dataIndex: 8,
      }),
    ).toEqual(["Forecast origin: latest observed demand"]);
    const priorForecastDetails =
      options.options.plugins.tooltip.callbacks.afterLabel({
        dataset: { label: "Previous-hour forecast" },
        dataIndex: 7,
      });
    expect(priorForecastDetails[0]).toMatch(/^Issued at /);
    expect(priorForecastDetails.slice(1)).toEqual([
      "Error vs actual: +3.0 MW",
      "Model: LoadStateWeatherEnsemble",
      "Cutoff-safe reconstruction with frozen model",
    ]);
    expect(
      options.options.plugins.tooltip.callbacks.label({
        dataset: { label: "Observed temperature" },
        raw: 25,
      }),
    ).toBe("Observed temperature: 25.0°C");
    expect(
      options.options.plugins.tooltip.callbacks.afterBody([{ dataIndex: 0 }]),
    ).toEqual(
      expect.arrayContaining([
        "TRA-demand gap: +30 MW",
        "System spin (corrected): 25 MW",
        "Spin adjustment: -5 MW",
      ]),
    );
  });

  it("keeps the standard operating scale and expands for visible extremes", () => {
    const replay = replayDashboardFixture.replay;
    if (!replay) {
      throw new Error("Replay fixture is required");
    }

    render(
      <ReplayLoadChart
        replay={{
          ...replay,
          status: { ...replay.status, mode: "historical_replay" },
          operational_history: [
            {
              timestamp: "2025-06-01T00:00:00-04:00",
              demand_mw: 795,
              generation_mw: 1725,
              spinning_reserve_mw: 25,
              available_capacity_mw: 1800,
              reserve_margin_percent: 51,
              temperature_c: 25,
              rainfall_mm_hr: 0,
              data_phase: "REPLAY_REVEALED",
            },
          ],
        }}
      />,
    );

    const chartProps = lineChartSpy.mock.calls.at(-1)?.[0] as {
      options: { scales: { y: { min: number; max: number } } };
    };
    expect(chartProps.options.scales.y).toMatchObject({ min: 700, max: 1800 });
  });
});
