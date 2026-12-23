import type {
  AccuracyRow,
  DayRecord,
  ModelStatus,
  PlanInput,
  PlanTest,
  StoredDay,
  TelemetryStatus,
} from "./types";
import type { ForecastData, WeatherData } from "../types/weather";
import type { StormTrackingSnapshot } from "../types/storm";

export const API = "/api/v1";
const TIMEOUT_MS = 30_000;

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const timeout = new AbortController();
  const timer = setTimeout(() => timeout.abort(), TIMEOUT_MS);
  init.signal?.addEventListener("abort", () => timeout.abort());
  try {
    const response = await fetch(API + path, { ...init, signal: timeout.signal });
    if (!response.ok) {
      const body = (await response.json().catch(() => null)) as { detail?: unknown } | null;
      throw new ApiError(
        typeof body?.detail === "string" ? body.detail : "WGDSS could not do that. Try again",
        response.status,
      );
    }
    return (await response.json()) as T;
  } catch (cause) {
    if (cause instanceof ApiError || init.signal?.aborted) throw cause;
    throw new ApiError("No answer from the WGDSS server", 0);
  } finally {
    clearTimeout(timer);
  }
}

const post = <T>(path: string, body: unknown, signal?: AbortSignal) =>
  request<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });

export const getDays = () => request<StoredDay[]>("/history/days");
export const getDay = (day: string, signal?: AbortSignal) =>
  request<DayRecord>(`/history/days/${day}`, { signal });
export const testPlan = (actions: PlanInput[], replaces: number, signal?: AbortSignal) =>
  post<PlanTest>("/plan/test", { actions, replaces }, signal);
export const savePlan = (body: {
  replaces: number;
  actions: PlanInput[];
  author: string;
  note: string;
}) => post<{ version: number }>("/plan", body);
export const getModel = () => request<ModelStatus>("/forecast/model");
export const getAccuracy = (days = 7) => request<AccuracyRow[]>(`/forecast/accuracy?days=${days}`);
export const getTelemetry = () => request<TelemetryStatus>("/telemetry/status");
export const getWeather = () => request<WeatherData>("/weather/current");
export const getWeatherForecast = () => request<ForecastData[]>("/weather/forecast?days=2");
export const getStorms = () => request<StormTrackingSnapshot>("/storm/tracking");

export interface ImportResult {
  files: number;
  first_hour: string;
  last_hour: string;
  hours_added: Record<string, number>;
  notes: string[];
}
export async function importReadings(file: File): Promise<ImportResult> {
  // No time limit: a year of exports takes a while.
  const response = await fetch(`${API}/telemetry/import`, { method: "POST", body: file });
  const body = (await response.json().catch(() => null)) as
    | (ImportResult & { detail?: unknown })
    | null;
  if (!response.ok || !body)
    throw new ApiError(
      typeof body?.detail === "string" ? body.detail : "The file could not be read",
      response.status,
    );
  return body;
}
