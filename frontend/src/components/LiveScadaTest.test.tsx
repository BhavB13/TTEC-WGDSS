import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { LiveScadaTestSession } from "../types/liveScadaExperiment";

const api = vi.hoisted(() => ({
  getStatus: vi.fn(),
  getLatest: vi.fn(),
  run: vi.fn(),
  upload: vi.fn(),
}));

vi.mock("../services/api", () => ({
  getLiveScadaExperimentStatus: api.getStatus,
  getLatestLiveScadaSession: api.getLatest,
  runLiveScadaSession: api.run,
  uploadLiveScadaSession: api.upload,
}));

vi.mock("./ReplayLoadChart", () => ({
  default: ({ boundaryTimestamp }: { boundaryTimestamp?: string | null }) => (
    <div data-testid="shared-overview-chart">{boundaryTimestamp}</div>
  ),
}));

import LiveScadaTest from "./LiveScadaTest";

const point = {
  timestamp: "2026-07-23T05:00:00-04:00",
  available_at: "2026-07-23T06:00:00-04:00",
  demand_mw: 1050,
  generation_tra_mw: 1250,
  spinning_reserve_mw: 85,
  available_capacity_ta_mw: 1450,
  temperature_c: 30,
  coverage_percent: {},
  quality_status: "GOOD",
  warnings: [],
};

const session: LiveScadaTestSession = {
  session_id: "test-session",
  experiment_label: "EXPERIMENTAL - HOLDOUT ACCURACY REPLAY",
  advisory_notice: "READ ONLY",
  created_at: "2026-07-27T12:00:00-04:00",
  source: {
    source_filename: "snapshot.xlsx",
    source_file_hash: "abc123",
    source_format: "xlsx_excel_export",
    source_timezone: "America/Port_of_Spain",
    imported_at: "2026-07-27T12:00:00-04:00",
    available_start: point.timestamp,
    available_end: "2026-07-23T11:00:00-04:00",
    latest_valid_timestamp: "2026-07-23T11:00:00-04:00",
    raw_record_count: 50,
    cleaned_record_count: 50,
    malformed_record_count: 0,
    duplicate_record_count: 0,
    future_record_count: 0,
    missing_required_variables: [],
    field_evidence: [],
    hourly_series: [point],
    warnings: [],
  },
  inference_snapshot: point,
  evaluation: {
    mode: "HOLDOUT_REPLAY",
    holdout_hours: 6,
    inference_boundary: point.timestamp,
    source_latest_timestamp: "2026-07-23T11:00:00-04:00",
    withheld_actual_hours: 6,
    label: "HOLDOUT ACCURACY REPLAY",
  },
  accuracy: {
    status: "AVAILABLE",
    sample_count: 1,
    mae_mw: 8,
    rmse_mw: 8,
    mape_percent: 0.8,
    points: [
      {
        horizon_hours: 1,
        timestamp: "2026-07-23T06:00:00-04:00",
        predicted_demand_mw: 1060,
        actual_demand_mw: 1052,
        error_mw: 8,
        absolute_error_mw: 8,
        absolute_percentage_error: 0.8,
      },
    ],
    message: "Scored against withheld rows",
  },
  model: {
    status: "READY",
    model_name: "Frozen test model",
    model_version: "v5",
    training_row_count: 5000,
    training_start_at: "2025-10-01T00:00:00",
    training_end_at: "2026-05-31T23:00:00",
    training_policy: "October-May only",
    snapshot_used_for_training: false,
    preprocessing_refit: false,
    warnings: [],
  },
  weather: {
    fetched_at: "2026-07-27T12:00:00-04:00",
    boundary_timestamp: point.timestamp,
    requested: false,
    applied_to_model: false,
    mode: "TRINIDAD_WEIGHTED_LIVE",
    alignment_status: "DISABLED",
    current: null,
    forecast: [],
    provider_names: [],
    response_hash: "weather-hash",
    warnings: [],
  },
  forecasts: [
    {
      horizon_hours: 1,
      forecast_timestamp: "2026-07-23T06:00:00-04:00",
      forecast_demand_mw: 1060,
      uncertainty_mw: 20,
      lower_bound_mw: 1027,
      upper_bound_mw: 1093,
      model_name: "Frozen test model",
      model_version: "v5",
      status: "MODEL_INFERENCE",
      reasons: [],
    },
  ],
  reference_forecasts: [],
  risk: [],
  validation_warnings: [],
  processing_metadata: {},
};

describe("LiveScadaTest", () => {
  beforeEach(() => {
    api.getStatus.mockResolvedValue({
      enabled: true,
      configured_source: false,
      latest_session_id: null,
      message: "Upload a snapshot",
    });
    api.getLatest.mockReset();
    api.run.mockReset();
    api.upload.mockReset();
    api.upload.mockResolvedValue(session);
  });

  it("uploads a workbook with the selected holdout and weather settings", async () => {
    const user = userEvent.setup();
    const { container } = render(<LiveScadaTest />);
    await screen.findByText("No imported test session");

    await user.click(screen.getByRole("button", { name: "Accuracy holdout" }));
    await user.selectOptions(screen.getByRole("combobox"), "6");
    await user.click(
      screen.getByRole("checkbox", {
        name: /Include weighted Trinidad weather/i,
      }),
    );
    const input = container.querySelector<HTMLInputElement>(
      'input[type="file"]',
    );
    if (!input) throw new Error("File input is required");
    const file = new File(["workbook"], "operator snapshot.xlsx", {
      type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    });
    await user.upload(input, file);
    await user.click(screen.getByRole("button", { name: "Import & forecast" }));

    await waitFor(() =>
      expect(api.upload).toHaveBeenCalledWith(file, {
        useWeather: false,
        evaluationMode: "HOLDOUT_REPLAY",
        holdoutHours: 6,
      }),
    );
    expect(await screen.findByTestId("shared-overview-chart")).toHaveTextContent(
      point.timestamp,
    );
    expect(screen.getByText("Scored against withheld rows")).toBeInTheDocument();
  });
});
