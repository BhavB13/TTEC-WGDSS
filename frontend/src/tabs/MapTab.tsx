import WeatherMap from "../components/WeatherMap";
import { getModel, getWeather } from "../lib/api";
import { useFetch } from "../lib/useFetch";
import { weigh } from "../lib/weather";

const show = (value: number | null | undefined, digits: number, unit: string) =>
  value == null ? "––" : `${value.toFixed(digits)} ${unit}`;

export default function MapTab() {
  const { data: weather, error } = useFetch(getWeather, 300_000);
  const { data: model } = useFetch(getModel, 600_000);
  const weighed = weigh(weather, model?.point_weights);
  const source = model?.weight_source;
  return (
    <div className="map-tab">
      <div className="map-facts">
        <b>Weather where the demand is</b>
        <span>{show(weighed?.temperature_c, 1, "°C")}</span>
        <span>Rain {show(weighed?.rainfall_mm_hr, 1, "mm/h")}</span>
        <span>Cloud {show(weighed?.cloud_cover_percent, 0, "%")}</span>
        <span>Wind {show(weighed?.wind_speed_kmh, 0, "km/h")}</span>
        <small title={model?.weight_reason ?? undefined}>
          {error
            ? weather
              ? "Weather is not updating"
              : "Weather is not available"
            : source === "learned"
              ? "Weights learned from past demand"
              : "Weights set by hand, from where people and businesses are"}
        </small>
      </div>
      <WeatherMap weather={weather} weighed={weighed} />
    </div>
  );
}
