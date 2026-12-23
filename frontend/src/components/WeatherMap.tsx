import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  CircleMarker,
  LayerGroup,
  LayersControl,
  MapContainer,
  Marker,
  Pane,
  Popup,
  Polyline,
  TileLayer,
  Tooltip,
  useMap,
  useMapEvents,
  type TileLayerProps,
} from "react-leaflet";
import { divIcon, type TileLayer as LeafletTileLayer } from "leaflet";
import "leaflet/dist/leaflet.css";

import {
  generationStations,
  loadCenters,
  substations,
  transmissionLines,
  type InfrastructurePoint,
} from "../data/infrastructureLayers";
import { trinidadAndTobagoBoundary } from "../data/trinidadAndTobagoBoundary";
import { API, getStorms } from "../lib/api";
import { useFetch } from "../lib/useFetch";
import type { WeighedWeather } from "../lib/weather";
import type { TemperatureSample, WeatherData } from "../types/weather";
import type { StormSystem } from "../types/storm";
import WindFlowLayer from "./WindFlowLayer";

interface WeatherMapProps {
  weather: WeatherData | null;
  weighed: WeighedWeather | null;
}

const DEFAULT_CENTER: [number, number] = [10.6918, -61.2225];
const WIND_DIRECTION_MARKER_POSITION: [number, number] = [11.28, -61.28];
const DEFAULT_ZOOM = 9;
const ATLANTIC_OVERVIEW_MIN_ZOOM = 3;
const CLOUDS = "Cloud (latest satellite)";
const RAIN = "Rainfall (latest satellite)";
const WIND = "Wind direction now";
const WIND_FLOW = "Wind flow now";
const POINTS = "Weather points and their weight";
const STORMS = "Hurricanes and tropical storms";
const SKY_REFRESH_MS = 10 * 60 * 1000;
const STORM_REFRESH_MS = 15 * 60 * 1000;
const BASE_TILE_LAYER_OPTIONS = {
  keepBuffer: 6,
  updateInterval: 100,
  updateWhenIdle: false,
  updateWhenZooming: true,
  detectRetina: false,
} as const;
const WEATHER_TILE_LAYER_OPTIONS = {
  keepBuffer: 10,
  updateInterval: 150,
  updateWhenIdle: true,
  updateWhenZooming: false,
  detectRetina: false,
  noWrap: true,
} as const;
const CLOUD_TILE_LAYER_OPTIONS = {
  keepBuffer: 10,
  updateInterval: 100,
  updateWhenIdle: false,
  updateWhenZooming: true,
  detectRetina: false,
  noWrap: true,
} as const;

// Pictures come through the WGDSS server, so only it needs internet access.
const tiles = (layer: string) => `${API}/map/tiles/${layer}/{z}/{x}/{y}`;

/** The layers this person last had on, so they survive a change of tab. */
const LAYERS_KEY = "wgdss-map-layers";
const BASE_KEY = "wgdss-map-base";
function savedLayers(): Set<string> {
  try {
    const saved = JSON.parse(localStorage.getItem(LAYERS_KEY) ?? "null") as unknown;
    if (Array.isArray(saved)) return new Set(saved as string[]);
  } catch {
    // Fall back to the usual layers.
  }
  return new Set([CLOUDS, RAIN, WIND, POINTS]);
}

type PinStyle = "generation" | "substation" | "load";

function pinIcon(label: string, style: PinStyle) {
  const palette: Record<
    PinStyle,
    { background: string; border: string; radius: string; shadow: string }
  > = {
    generation: {
      background: "linear-gradient(180deg, rgba(34,197,94,0.95), rgba(21,128,61,0.9))",
      border: "rgba(187,247,208,0.95)",
      radius: "9999px",
      shadow: "0 0 12px rgba(34,197,94,0.38)",
    },
    substation: {
      background: "linear-gradient(180deg, rgba(245,158,11,0.95), rgba(180,83,9,0.92))",
      border: "rgba(254,215,170,0.95)",
      radius: "10px",
      shadow: "0 0 12px rgba(245,158,11,0.34)",
    },
    load: {
      background: "linear-gradient(180deg, rgba(34,211,238,0.95), rgba(8,145,178,0.92))",
      border: "rgba(207,250,254,0.95)",
      radius: "12px",
      shadow: "0 0 12px rgba(34,211,238,0.34)",
    },
  };

  const colors = palette[style];

  return divIcon({
    className: "",
    html: `
      <div style="
        width: 28px;
        height: 28px;
        display: flex;
        align-items: center;
        justify-content: center;
        border-radius: ${colors.radius};
        border: 2px solid ${colors.border};
        background: ${colors.background};
        box-shadow: ${colors.shadow};
        color: #f8fafc;
        font-size: 11px;
        font-weight: 800;
      ">
        ${label}
      </div>
    `,
    iconSize: [28, 28],
    iconAnchor: [14, 14],
    popupAnchor: [0, -12],
  });
}

const generationIcon = pinIcon("G", "generation");
const substationIcon = pinIcon("S", "substation");
const loadIcon = pinIcon("L", "load");

function getCompassDirection(directionDegrees: number): string {
  const directions = [
    "N",
    "NNE",
    "NE",
    "ENE",
    "E",
    "ESE",
    "SE",
    "SSE",
    "S",
    "SSW",
    "SW",
    "WSW",
    "W",
    "WNW",
    "NW",
    "NNW",
  ];
  const normalizedDirection = ((directionDegrees % 360) + 360) % 360;
  return directions[Math.round(normalizedDirection / 22.5) % directions.length];
}

const TEMPERATURES: [number, string, string][] = [
  [-Infinity, "#38bdf8", "under 28 °C"],
  [28, "#34d399", "28–30"],
  [30, "#fbbf24", "30–32"],
  [32, "#fb7185", "32 and over"],
];
const temperaturePointColor = (temperature: number) =>
  TEMPERATURES.filter(([from]) => temperature >= from).at(-1)![1];

function temperaturePointRadius(
  sample: TemperatureSample,
  zoom: number,
): number {
  const weightRadius = 4 + sample.effective_weight_percent / 1.6;
  const zoomScale = Math.max(0.72, Math.min(1.12, 0.75 + (zoom - 6) * 0.1));
  return Math.max(4, Math.min(16, weightRadius * zoomScale));
}

function windDirectionIcon(
  directionDegrees: number,
  directionLabel: string,
  zoom: number,
) {
  const flowDirection = (directionDegrees + 180) % 360;
  const normalizedZoom = Math.max(3, Math.min(11, zoom));
  const zoomScale = 0.82 + (normalizedZoom - 3) * 0.07;
  const markerSize = Math.round(52 * zoomScale);
  const iconSize = Math.max(36, markerSize);
  const arrowHeight = Math.max(22, Math.round(iconSize * 0.58));
  const arrowWidth = Math.max(4, Math.round(iconSize * 0.08));
  const labelFontSize = Math.max(10, Math.round(11 * zoomScale));
  const labelOffset = Math.max(34, Math.round(iconSize * 0.78));
  const chipPaddingX = Math.max(10, Math.round(12 * zoomScale));
  const chipPaddingY = Math.max(4, Math.round(5 * zoomScale));

  return divIcon({
    className: "",
    html: `
      <div style="
        position: relative;
        width: ${iconSize}px;
        height: ${iconSize}px;
      ">
        <div style="
          position: absolute;
          left: 50%;
          bottom: ${labelOffset}px;
          transform: translateX(-50%);
          padding: ${chipPaddingY}px ${chipPaddingX}px;
          border: 1px solid rgba(165, 243, 252, 0.72);
          border-radius: 9999px;
          background: rgba(2, 12, 27, 0.92);
          box-shadow: 0 0 18px rgba(34, 211, 238, 0.2);
          color: #ecfeff;
          font-size: ${labelFontSize}px;
          font-weight: 700;
          line-height: 1;
          letter-spacing: 0.08em;
          white-space: nowrap;
          text-transform: uppercase;
        ">${directionLabel}</div>
        <div style="
          width: ${iconSize}px;
          height: ${iconSize}px;
          display: flex;
          align-items: center;
          justify-content: center;
          border: 2px solid rgba(165, 243, 252, 0.95);
          border-radius: 9999px;
          background: rgba(8, 47, 73, 0.88);
          box-shadow: 0 0 18px rgba(34, 211, 238, 0.45);
        ">
          <div style="
            width: ${arrowWidth}px;
            height: ${arrowHeight}px;
            position: relative;
            border-radius: 9999px;
            background: #ecfeff;
            transform: rotate(${flowDirection}deg);
            transform-origin: center;
          ">
          <div style="
            position: absolute;
            top: -2px;
            left: 50%;
            width: ${Math.max(10, Math.round(iconSize * 0.22))}px;
            height: ${Math.max(10, Math.round(iconSize * 0.22))}px;
            border-top: ${Math.max(3, Math.round(iconSize * 0.07))}px solid #ecfeff;
            border-left: ${Math.max(3, Math.round(iconSize * 0.07))}px solid #ecfeff;
            transform: translateX(-50%) rotate(45deg);
          "></div>
        </div>
      </div>
    `,
    iconSize: [iconSize, iconSize + labelOffset],
    iconAnchor: [iconSize / 2, iconSize / 2],
    popupAnchor: [0, -Math.round(iconSize * 0.6)],
  });
}

function WindDirectionMarker({
  windDirection,
  windSpeedKmh,
  providerName,
}: {
  windDirection: number;
  windSpeedKmh: number;
  providerName: string;
}) {
  const map = useMap();
  const [zoom, setZoom] = useState(() => map.getZoom());
  const directionLabel = `Wind ${getCompassDirection(windDirection)}`;
  const icon = useMemo(
    () => windDirectionIcon(windDirection, directionLabel, zoom),
    [directionLabel, windDirection, zoom],
  );

  useMapEvents({
    zoomend() {
      setZoom(map.getZoom());
    },
  });

  return (
    <Marker position={WIND_DIRECTION_MARKER_POSITION} icon={icon}>
      <Popup>
        <b>Wind now</b>
        <br />
        From {getCompassDirection(windDirection)} ({windDirection.toFixed(0)}°) at{" "}
        {windSpeedKmh.toFixed(0)} km/h
        <br />
        <small>Source: {providerName}</small>
      </Popup>
    </Marker>
  );
}

function WeatherSamplingNetwork({
  samples,
}: {
  samples: TemperatureSample[];
}) {
  const map = useMap();
  const [zoom, setZoom] = useState(() => map.getZoom());

  useMapEvents({
    zoomend() {
      setZoom(map.getZoom());
    },
  });

  return (
    <>
      {samples.map((sample) => (
        <CircleMarker
          key={sample.id}
          center={[sample.latitude, sample.longitude]}
          pane="weather-sampling-points"
          radius={temperaturePointRadius(sample, zoom)}
          pathOptions={{
            className: "wgdss-weather-sample",
            color: "#cffafe",
            fillColor: temperaturePointColor(sample.temperature_c),
            fillOpacity: 0.82,
            opacity: 0.9,
            weight: 1.1,
          }}
        >
          <Tooltip
            direction="top"
            offset={[0, -4]}
            opacity={1}
            className="wgdss-weather-sample-tooltip"
          >
            <b>{sample.name}</b>
            <br />
            {sample.temperature_c.toFixed(1)} °C, weight {sample.effective_weight_percent.toFixed(1)}%
          </Tooltip>
          <Popup>
            <b>{sample.name}</b>
            <br />
            Temperature {show(sample.temperature_c, 1, " °C")}
            <br />
            Humidity {show(sample.humidity_percent, 0, "%")}
            <br />
            Rain {show(sample.rainfall_mm_hr, 1, " mm/h")}
            <br />
            Cloud {show(sample.cloud_cover_percent, 0, "%")}
            <br />
            Wind {show(sample.wind_speed_kmh, 0, " km/h")}
            <br />
            Weight in the forecast {sample.effective_weight_percent.toFixed(1)}%
            <br />
            <small>{sample.notes}</small>
          </Popup>
        </CircleMarker>
      ))}
    </>
  );
}

function Places({
  kind,
  places,
  icon,
}: {
  kind: string;
  places: InfrastructurePoint[];
  icon: typeof loadIcon;
}) {
  return (
    <LayerGroup>
      {places.map((place) => (
        <Marker key={place.id} position={[place.lat, place.lon]} icon={icon}>
          <Tooltip direction="top" offset={[0, -14]}>
            {kind}: {place.name}
          </Tooltip>
          <Popup>
            <b>{place.name}</b>
            <br />
            {kind}, {place.region}
          </Popup>
        </Marker>
      ))}
    </LayerGroup>
  );
}

const show = (value: number | null | undefined, digits: number, unit: string) =>
  value == null ? "not known" : `${value.toFixed(digits)}${unit}`;

export default function WeatherMap({ weather, weighed }: WeatherMapProps) {
  const [layers, setLayers] = useState(savedLayers);
  // Leaflet owns the tick boxes after the first drawing.
  const [first] = useState(layers);
  const [base] = useState(() => localStorage.getItem(BASE_KEY) ?? "Satellite");
  const [missing, setMissing] = useState<ReadonlySet<string>>(new Set());
  const [flow, setFlow] = useState<"loading" | "active" | "error">("loading");
  const [stormNote, setStormNote] = useState<string | null>(null);

  useEffect(() => {
    localStorage.setItem(LAYERS_KEY, JSON.stringify([...layers]));
  }, [layers]);

  const report = useCallback((name: string, gone: boolean) => {
    setMissing((old) => {
      if (old.has(name) === gone) return old;
      const next = new Set(old);
      if (gone) next.add(name);
      else next.delete(name);
      return next;
    });
  }, []);

  const windFrom = weather?.wind_direction_deg;
  const notes = [
    layers.has(CLOUDS) && missing.has("cloud") ? "Cloud pictures are not available" : null,
    layers.has(RAIN) && missing.has("rain") ? "Rainfall pictures are not available" : null,
    layers.has(WIND_FLOW)
      ? { active: null, loading: "Loading wind flow", error: "Wind flow is not available" }[flow]
      : null,
    stormNote,
  ].filter(Boolean);

  return (
    <div className="map">
      <MapContainer
        center={DEFAULT_CENTER}
        zoom={DEFAULT_ZOOM}
        minZoom={ATLANTIC_OVERVIEW_MIN_ZOOM}
        maxZoom={11}
        fadeAnimation={false}
        className="wgdss-weather-map"
      >
        <MapResizeSync />
        <LayerMemory onChange={setLayers} />
        {layers.has(WIND_FLOW) ? <WindFlowLayer onStatusChange={setFlow} /> : null}
        <Pane name="weather-sampling-points" style={{ zIndex: 565 }} />

        <LayersControl position="topright" collapsed={false}>
          <LayersControl.BaseLayer checked={base === "Satellite"} name="Satellite">
            <TileLayer
              attribution="NASA GIBS"
              url={tiles("satellite")}
              maxNativeZoom={8}
              maxZoom={11}
              {...BASE_TILE_LAYER_OPTIONS}
            />
          </LayersControl.BaseLayer>
          <LayersControl.BaseLayer checked={base !== "Satellite"} name="Street map">
            <TileLayer
              attribution="© OpenStreetMap contributors"
              url={tiles("street")}
              {...BASE_TILE_LAYER_OPTIONS}
            />
          </LayersControl.BaseLayer>

          <LayersControl.Overlay checked={first.has(CLOUDS)} name={CLOUDS}>
            <SkyPictures
              name="cloud"
              attribution="Cloud: NASA/NOAA GOES-East"
              opacity={0.78}
              zIndex={500}
              onReport={report}
              {...CLOUD_TILE_LAYER_OPTIONS}
            />
          </LayersControl.Overlay>
          <LayersControl.Overlay checked={first.has(RAIN)} name={RAIN}>
            <SkyPictures
              name="rain"
              attribution="Rain: NASA GPM"
              opacity={0.72}
              zIndex={490}
              onReport={report}
              {...WEATHER_TILE_LAYER_OPTIONS}
            />
          </LayersControl.Overlay>
          <LayersControl.Overlay checked={first.has(WIND)} name={WIND}>
            <LayerGroup>
              {weather && windFrom != null && Number.isFinite(windFrom) ? (
                <WindDirectionMarker
                  windDirection={windFrom}
                  windSpeedKmh={weather.wind_speed_kmh}
                  providerName={weather.provider_name}
                />
              ) : null}
            </LayerGroup>
          </LayersControl.Overlay>
          <LayersControl.Overlay checked={first.has(WIND_FLOW)} name={WIND_FLOW}>
            <LayerGroup />
          </LayersControl.Overlay>
          <LayersControl.Overlay checked={first.has(POINTS)} name={POINTS}>
            <LayerGroup>
              <WeatherSamplingNetwork samples={weighed?.samples ?? []} />
            </LayerGroup>
          </LayersControl.Overlay>
          <LayersControl.Overlay checked={first.has(STORMS)} name={STORMS}>
            <LayerGroup>
              {layers.has(STORMS) ? <Storms onNote={setStormNote} /> : null}
            </LayerGroup>
          </LayersControl.Overlay>
          <LayersControl.Overlay checked={first.has("Generation stations")} name="Generation stations">
            <Places kind="Generation station" places={generationStations} icon={generationIcon} />
          </LayersControl.Overlay>
          <LayersControl.Overlay checked={first.has("Substations")} name="Substations">
            <Places kind="Substation" places={substations} icon={substationIcon} />
          </LayersControl.Overlay>
          <LayersControl.Overlay checked={first.has("Load centres")} name="Load centres">
            <Places kind="Load centre" places={loadCenters} icon={loadIcon} />
          </LayersControl.Overlay>
          <LayersControl.Overlay checked={first.has("Transmission lines")} name="Transmission lines">
            <LayerGroup>
              {transmissionLines.map((line) => (
                <Polyline
                  key={line.id}
                  positions={line.coordinates}
                  pathOptions={{ color: "#60a5fa", weight: 4, opacity: 0.85, dashArray: "8 8" }}
                >
                  <Tooltip sticky>{line.name}</Tooltip>
                </Polyline>
              ))}
            </LayerGroup>
          </LayersControl.Overlay>
        </LayersControl>

        <Pane name="country-boundary" style={{ zIndex: 550, pointerEvents: "none" }}>
          {trinidadAndTobagoBoundary.map((ring, index) => (
            <LayerGroup key={`country-boundary-${index}`}>
              {[
                { color: "#020617", weight: 6, opacity: 0.88 },
                { color: "#67e8f9", weight: 2.5, opacity: 1 },
              ].map((line) => (
                <Polyline
                  key={line.color}
                  positions={ring}
                  interactive={false}
                  pathOptions={{ ...line, lineCap: "round", lineJoin: "round" }}
                />
              ))}
            </LayerGroup>
          ))}
        </Pane>
      </MapContainer>
      {notes.length ? <p className="map-note">{notes.join(". ")}</p> : null}
      <details className="map-key" open>
        <summary>Map key</summary>
        <ul>
          <li>
            <span className="key-dots">
              <i style={{ width: 8, height: 8 }} />
              <i style={{ width: 16, height: 16 }} />
            </span>
            Weather point. Bigger means more weight in the forecast
          </li>
          <li>
            <span className="key-temps">
              {TEMPERATURES.map(([, colour, text]) => (
                <span key={text}>
                  <i style={{ background: colour }} />
                  {text}
                </span>
              ))}
            </span>
          </li>
          <li>
            <b className="pin green">G</b> Generation station
          </li>
          <li>
            <b className="pin amber">S</b> Substation
          </li>
          <li>
            <b className="pin cyan">L</b> Load centre
          </li>
        </ul>
        <small>Cloud and rain pictures are the latest published, often some hours old for rain.</small>
      </details>
    </div>
  );
}

/** Satellite pictures that are fetched again while the map stays open. */
function SkyPictures({
  name,
  onReport,
  ...options
}: Omit<TileLayerProps, "url" | "eventHandlers"> & {
  name: "cloud" | "rain";
  onReport: (name: string, gone: boolean) => void;
}) {
  const layer = useRef<LeafletTileLayer | null>(null);
  const count = useRef(0);
  useEffect(() => {
    const timer = window.setInterval(() => layer.current?.redraw(), SKY_REFRESH_MS);
    return () => window.clearInterval(timer);
  }, []);
  const events = useMemo(
    () => ({
      loading: () => {
        count.current = 0;
      },
      tileload: () => {
        count.current += 1;
        onReport(name, false);
      },
      load: () => onReport(name, count.current === 0),
    }),
    [name, onReport],
  );
  return (
    <TileLayer
      ref={layer}
      url={tiles(name)}
      maxNativeZoom={6}
      maxZoom={11}
      pane="overlayPane"
      eventHandlers={events}
      {...options}
    />
  );
}

/** Shown, and asked for, only while its layer is on. */
function Storms({ onNote }: { onNote: (note: string | null) => void }) {
  const { data, error } = useFetch(getStorms, STORM_REFRESH_MS);
  const down = error !== null || data?.status === "unavailable";
  const none = data?.active_storms.length === 0;
  useEffect(() => {
    onNote(down ? "Storm tracking is not available" : none ? "No active Atlantic storms" : null);
    return () => onNote(null);
  }, [down, none, onNote]);
  return (
    <>
      {(data?.active_storms ?? []).map((storm) => {
        const position = getStormPosition(storm);
        if (!position) return null;
        const palette = getStormPalette(storm.classification);
        const title = storm.name ?? storm.classification_label ?? "Active storm";
        return (
          <CircleMarker
            key={storm.id}
            center={position}
            radius={getStormRadius(storm.intensity_knots)}
            pathOptions={{
              color: palette.stroke,
              fillColor: palette.fill,
              fillOpacity: 0.45,
              weight: 2,
            }}
          >
            <Tooltip sticky>{title}</Tooltip>
            <Popup>
              <b>{title}</b>
              <br />
              {storm.classification_label ?? storm.classification ?? "Storm"}
              <br />
              Wind {show(storm.intensity_knots, 0, " knots")}, pressure{" "}
              {show(storm.pressure_mb, 0, " mb")}
              <br />
              Moving {show(storm.movement_direction_deg, 0, "°")} at{" "}
              {show(storm.movement_speed_mph, 0, " mph")}
              {storm.public_advisory?.url ? (
                <>
                  <br />
                  <a href={storm.public_advisory.url} target="_blank" rel="noreferrer">
                    Public advisory
                  </a>
                </>
              ) : null}
            </Popup>
          </CircleMarker>
        );
      })}
    </>
  );
}

function LayerMemory({ onChange }: { onChange: (update: (old: Set<string>) => Set<string>) => void }) {
  useMapEvents({
    overlayadd: (event) => onChange((old) => new Set(old).add(event.name)),
    overlayremove: (event) =>
      onChange((old) => new Set([...old].filter((name) => name !== event.name))),
    baselayerchange: (event) => localStorage.setItem(BASE_KEY, event.name),
  });
  return null;
}

function getStormPalette(classification?: string | null) {
  const normalized = (classification ?? "").trim().toUpperCase();
  if (normalized.includes("HURRICANE") || normalized === "HU") {
    return { stroke: "#ef4444", fill: "#f97316" };
  }
  if (normalized.includes("STORM") || normalized === "TS" || normalized === "STS") {
    return { stroke: "#f59e0b", fill: "#fb7185" };
  }
  if (normalized.includes("DEPRESSION") || normalized === "TD") {
    return { stroke: "#60a5fa", fill: "#38bdf8" };
  }
  if (normalized === "PTC") {
    return { stroke: "#a855f7", fill: "#c084fc" };
  }
  return { stroke: "#22d3ee", fill: "#06b6d4" };
}

function getStormRadius(intensityKnots?: number | null) {
  const intensity = intensityKnots ?? 0;
  return Math.max(7, Math.min(18, 7 + intensity / 10));
}

function getStormPosition(storm: StormSystem): [number, number] | null {
  if (storm.latitude_numeric != null && storm.longitude_numeric != null) {
    return [storm.latitude_numeric, storm.longitude_numeric];
  }

  const latitude = parseStormCoordinate(storm.latitude);
  const longitude = parseStormCoordinate(storm.longitude);
  if (latitude == null || longitude == null) {
    return null;
  }

  return [latitude, longitude];
}

function parseStormCoordinate(value?: string | null): number | null {
  if (!value) {
    return null;
  }

  const trimmed = value.trim().toUpperCase();
  const match = trimmed.match(/^([0-9]+(?:\.[0-9]+)?)([NSEW])$/);
  if (!match) {
    const numeric = Number(trimmed);
    return Number.isFinite(numeric) ? numeric : null;
  }

  const magnitude = Number(match[1]);
  if (!Number.isFinite(magnitude)) {
    return null;
  }

  const direction = match[2];
  return direction === "S" || direction === "W" ? -magnitude : magnitude;
}

function MapResizeSync() {
  const map = useMap();

  useEffect(() => {
    const invalidate = () => {
      window.requestAnimationFrame(() => {
        map.invalidateSize();
      });
    };

    invalidate();

    const handleResize = () => invalidate();
    window.addEventListener("resize", handleResize);

    const container = map.getContainer();
    const observer =
      typeof ResizeObserver !== "undefined" ? new ResizeObserver(handleResize) : null;

    observer?.observe(container);

    return () => {
      window.removeEventListener("resize", handleResize);
      observer?.disconnect();
    };
  }, [map]);

  return null;
}
