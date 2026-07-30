import type {
  DashboardSnapshot,
  CapacityPlan,
  CapacityStartActionInput,
  ForecastData,
  GridStatus,
  ProbabilityData,
  RecommendationData,
  WeatherData,
  ReplayStatus,
} from "../types/dashboard";
import type { StormTrackingSnapshot } from "../types/storm";
import type {
  LiveScadaExperimentStatus,
  LiveScadaTestSession,
} from "../types/liveScadaExperiment";

const API_BASE_URL = (
  (
    import.meta as ImportMeta & {
      env?: Record<string, string | undefined>;
    }
  ).env?.VITE_API_BASE_URL ?? ""
).replace(/\/$/, "");
const DASHBOARD_SNAPSHOT_PATH = "/api/v1/dashboard/snapshot";
const LIVE_WEATHER_CURRENT_PATH = "/api/v1/weather/current";
const LIVE_WEATHER_FORECAST_PATH = "/api/v1/weather/forecast?days=2";
const STORM_TRACKING_PATH = "/api/v1/storm/tracking";
const REPLAY_CONTROL_PATH = "/api/v1/replay/control";
const CAPACITY_PLAN_EVALUATE_PATH = "/api/v1/capacity-plan/evaluate";
const LIVE_SCADA_EXPERIMENT_PATH = "/api/v1/experiments/live-scada-snapshot";

async function requestJson<T>(
  path: string,
  init?: RequestInit,
  timeoutMs = 20_000,
): Promise<T> {
  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => controller.abort(), timeoutMs);

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers: {
        Accept: "application/json",
        ...(init?.headers ?? {}),
      },
      signal: init?.signal ?? controller.signal,
    });
  } catch (cause) {
    if (cause instanceof Error && cause.name === "AbortError") {
      throw new Error(`Request timed out after ${Math.round(timeoutMs / 1000)} seconds`);
    }
    throw cause;
  } finally {
    window.clearTimeout(timeoutId);
  }

  if (!response.ok) {
    const message = await readErrorMessage(response);
    throw new Error(message);
  }

  return (await response.json()) as T;
}

async function readErrorMessage(response: Response): Promise<string> {
  try {
    const payload = (await response.json()) as { detail?: string };
    return payload.detail || `Request failed with status ${response.status}`;
  } catch {
    return `Request failed with status ${response.status}`;
  }
}

export async function getDashboardSnapshot(options?: {
  forceRefresh?: boolean;
  selectedDate?: string | null;
}): Promise<DashboardSnapshot> {
  const forceRefresh = options?.forceRefresh ?? false;
  const params = new URLSearchParams();
  if (forceRefresh) params.set("force_refresh", "true");
  if (options?.selectedDate) params.set("selected_date", options.selectedDate);
  const path = `${DASHBOARD_SNAPSHOT_PATH}?${params.toString()}`;
  return requestJson<DashboardSnapshot>(path);
}

export async function getLiveWeatherDisplay(): Promise<{
  weather: WeatherData;
  forecast: ForecastData[];
  fetchedAt: string;
}> {
  const [weather, forecast] = await Promise.all([
    requestJson<WeatherData>(LIVE_WEATHER_CURRENT_PATH),
    requestJson<ForecastData[]>(LIVE_WEATHER_FORECAST_PATH),
  ]);
  return {
    weather,
    forecast,
    fetchedAt: new Date().toISOString(),
  };
}

export async function getLiveCurrentWeather(): Promise<WeatherData> {
  return requestJson<WeatherData>(LIVE_WEATHER_CURRENT_PATH);
}

export async function getCurrentWeather(): Promise<WeatherData> {
  const snapshot = await getDashboardSnapshot();
  return snapshot.weather;
}

export async function getForecast(): Promise<ForecastData[]> {
  const snapshot = await getDashboardSnapshot();
  return snapshot.forecast.items;
}

export async function getGridStatus(): Promise<GridStatus> {
  const snapshot = await getDashboardSnapshot();
  return snapshot.grid;
}

export async function getRecommendation(): Promise<RecommendationData> {
  const snapshot = await getDashboardSnapshot();
  return snapshot.recommendation;
}

export async function getProbability(): Promise<ProbabilityData> {
  const snapshot = await getDashboardSnapshot();
  return snapshot.probability;
}

export async function getStormTracking(options?: {
  forceRefresh?: boolean;
}): Promise<StormTrackingSnapshot> {
  const forceRefresh = options?.forceRefresh ?? true;
  const path = forceRefresh
    ? `${STORM_TRACKING_PATH}?force_refresh=true`
    : STORM_TRACKING_PATH;
  return requestJson<StormTrackingSnapshot>(path);
}

export async function controlReplay(input: {
  action: "play" | "pause" | "reset" | "step" | "configure" | "seek";
  step_minutes?: number;
  speed_multiplier?: number;
  target_date?: string;
  target_hour?: number;
}): Promise<ReplayStatus> {
  return requestJson<ReplayStatus>(REPLAY_CONTROL_PATH, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
}

export async function evaluateCapacityPlan(input: {
  snapshot_id: string;
  actions: CapacityStartActionInput[];
}): Promise<CapacityPlan> {
  return requestJson<CapacityPlan>(CAPACITY_PLAN_EVALUATE_PATH, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
}

export function getLiveScadaExperimentStatus(): Promise<LiveScadaExperimentStatus> {
  return requestJson<LiveScadaExperimentStatus>(`${LIVE_SCADA_EXPERIMENT_PATH}/status`);
}

export function getLatestLiveScadaSession(): Promise<LiveScadaTestSession> {
  return requestJson<LiveScadaTestSession>(
    `${LIVE_SCADA_EXPERIMENT_PATH}/sessions/latest`,
  );
}

export function runLiveScadaSession(options?: {
  useWeather?: boolean;
  evaluationMode?: "LATEST_AS_LIVE" | "HOLDOUT_REPLAY";
  holdoutHours?: number;
}): Promise<LiveScadaTestSession> {
  const params = new URLSearchParams({
    use_weather: String(options?.useWeather ?? true),
    evaluation_mode: options?.evaluationMode ?? "LATEST_AS_LIVE",
    holdout_hours: String(options?.holdoutHours ?? 6),
  });
  return requestJson<LiveScadaTestSession>(
    `${LIVE_SCADA_EXPERIMENT_PATH}/sessions/run?${params.toString()}`,
    { method: "POST" },
    90_000,
  );
}

export function uploadLiveScadaSession(
  file: File,
  options: {
    useWeather: boolean;
    evaluationMode: "LATEST_AS_LIVE" | "HOLDOUT_REPLAY";
    holdoutHours: number;
  },
): Promise<LiveScadaTestSession> {
  const body = new FormData();
  body.set("file", file, file.name);
  body.set("use_weather", String(options.useWeather));
  body.set("evaluation_mode", options.evaluationMode);
  body.set("holdout_hours", String(options.holdoutHours));
  return requestJson<LiveScadaTestSession>(
    `${LIVE_SCADA_EXPERIMENT_PATH}/sessions/upload`,
    { method: "POST", body },
    90_000,
  );
}
