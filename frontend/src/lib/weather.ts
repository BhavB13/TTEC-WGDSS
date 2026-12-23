import type { ModelStatus } from "./types";
import type { TemperatureSample, WeatherData } from "../types/weather";

export interface WeighedWeather {
  samples: TemperatureSample[];
  temperature_c: number | null;
  rainfall_mm_hr: number | null;
  cloud_cover_percent: number | null;
  wind_speed_kmh: number | null;
}

type Reading = "temperature_c" | "rainfall_mm_hr" | "cloud_cover_percent" | "wind_speed_kmh";

/**
 * The points as the forecast weighs them, so the map shows the weighting that is
 * really in use. Points without a reading share their weight among the others.
 */
export function weigh(
  weather: WeatherData | null,
  weights: ModelStatus["point_weights"] | undefined,
): WeighedWeather | null {
  if (!weather) return null;
  const raw = (weather.weather_aggregation ?? weather.temperature_aggregation)?.samples ?? [];
  const inUse = new Map((weights ?? []).map((item) => [item.id, item.weight_percent]));
  const samples = raw
    .filter((item) => Number.isFinite(item.temperature_c))
    .map((item) => ({
      ...item,
      effective_weight_percent: inUse.size
        ? (inUse.get(item.id) ?? 0)
        : item.effective_weight_percent,
    }));
  const total = samples.reduce((sum, item) => sum + item.effective_weight_percent, 0);
  for (const item of samples)
    item.effective_weight_percent = total ? (100 * item.effective_weight_percent) / total : 0;
  const mean = (name: Reading): number | null => {
    const known = samples.filter((item) => item[name] != null);
    const share = known.reduce((sum, item) => sum + item.effective_weight_percent, 0);
    if (!share) return weather[name] ?? null;
    return known.reduce((sum, item) => sum + item[name]! * item.effective_weight_percent, 0) / share;
  };
  return {
    samples,
    temperature_c: mean("temperature_c"),
    rainfall_mm_hr: mean("rainfall_mm_hr"),
    cloud_cover_percent: mean("cloud_cover_percent"),
    wind_speed_kmh: mean("wind_speed_kmh"),
  };
}
