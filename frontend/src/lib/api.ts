import type {
  AccessState,
  Account,
  AccuracyRow,
  ActivityRow,
  DayRecord,
  Me,
  ModelStatus,
  PlanInput,
  PlanTest,
  ProgramStatus,
  Role,
  ScadaTest,
  SettingValues,
  SettingsView,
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

/** Sent when the server no longer knows this browser. */
export const SIGNED_OUT = "wgdss-signed-out";
/** Sent when something was refused: what this person may do has changed. */
export const REFUSED = "wgdss-refused";
export const signedOut = () => window.dispatchEvent(new Event(SIGNED_OUT));

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const timeout = new AbortController();
  const timer = setTimeout(() => timeout.abort(), TIMEOUT_MS);
  init.signal?.addEventListener("abort", () => timeout.abort());
  try {
    const response = await fetch(API + path, { ...init, signal: timeout.signal });
    if (!response.ok) {
      if (response.status === 401 && path !== "/access/sign-in") signedOut();
      if (response.status === 403) window.dispatchEvent(new Event(REFUSED));
      const body = (await response.json().catch(() => null)) as { detail?: unknown } | null;
      throw new ApiError(
        typeof body?.detail === "string" ? body.detail : "WGDSS could not do that. Try again",
        response.status,
      );
    }
    return (response.status === 204 ? undefined : await response.json()) as T;
  } catch (cause) {
    if (cause instanceof ApiError || init.signal?.aborted) throw cause;
    throw new ApiError("No answer from the WGDSS server", 0);
  } finally {
    clearTimeout(timer);
  }
}

const post = <T>(path: string, body: unknown, signal?: AbortSignal, method = "POST") =>
  request<T>(path, {
    method,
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
  note: string;
}) => post<{ version: number }>("/plan", body);
export const getAccess = () => request<AccessState>("/access/state");
export const signIn = (username: string, password: string) =>
  post<Me>("/access/sign-in", { username, password });
export const setUp = (username: string, name: string, password: string) =>
  post<Me>("/access/setup", { username, name, password });
export const signOut = () => post<void>("/access/sign-out", {});
export const changePassword = (old: string, fresh: string) =>
  post<void>("/access/password", { old, new: fresh });
export const getAccounts = () => request<Account[]>("/access/accounts");
export const addAccount = (body: {
  username: string;
  name: string;
  role: Role;
  password: string;
}) => post<Account>("/access/accounts", body);
export const changeAccount = (
  id: number,
  body: { role?: Role; active?: boolean; password?: string },
) => post<Account>(`/access/accounts/${id}`, body, undefined, "PATCH");
export const getActivity = () => request<ActivityRow[]>("/access/activity");

export const getProgram = () => request<ProgramStatus>("/admin/status");
export const backUpNow = () => post<ProgramStatus>("/admin/backup", {});
export const getSettings = () => request<SettingsView>("/admin/settings");
export const saveSettings = (changes: SettingValues) =>
  post<{ instance: string; changed: string[]; restarting: boolean }>(
    "/admin/settings",
    { changes },
    undefined,
    "PUT",
  );
export const testScada = (changes: SettingValues) =>
  post<ScadaTest>("/admin/settings/test-scada", { changes });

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
  if (response.status === 401) signedOut();
  if (response.status === 403) window.dispatchEvent(new Event(REFUSED));
  if (!response.ok || !body)
    throw new ApiError(
      typeof body?.detail === "string" ? body.detail : "The file could not be read",
      response.status,
    );
  return body;
}
