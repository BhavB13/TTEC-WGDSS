import { API } from "./api";

export interface WindFieldSample {
  latitude: number;
  longitude: number;
  speedKmh: number;
  directionDegrees: number;
}

export const WIND_FIELD_EXTENT = { south: 8, west: -65, north: 14, east: -57 } as const;

/** The server keeps the answer for 15 minutes, so every screen shares one request. */
export async function getCurrentWindField(signal?: AbortSignal): Promise<WindFieldSample[]> {
  const response = await fetch(`${API}/map/wind`, { signal });
  if (!response.ok) throw new Error("Wind flow is not available");
  const points = (await response.json()) as {
    latitude: number;
    longitude: number;
    speed_kmh: number;
    from_degrees: number;
  }[];
  if (!points.length) throw new Error("Wind flow is not available");
  return points.map((point) => ({
    latitude: point.latitude,
    longitude: point.longitude,
    speedKmh: point.speed_kmh,
    directionDegrees: point.from_degrees,
  }));
}
