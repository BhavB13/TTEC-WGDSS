import { describe, expect, it } from "vitest";

import { NOW } from "../test/overview";
import type { WeatherData } from "../types/weather";
import { ago, clock, dayKey, dayNoon, dayName, nextAt, toIso, when } from "./time";
import { weigh } from "./weather";
import { chance, heldBack } from "./words";

describe("time is always Trinidad time", () => {
  it("shows the control-room clock whatever the computer is set to", () => {
    expect(clock("2026-05-20T18:20:00Z")).toBe("14:20");
    expect(clock("2026-05-20T04:00:00Z")).toBe("00:00");
    expect(dayKey(Date.parse("2026-05-20T03:59:00Z"))).toBe("2026-05-19");
    expect(dayName(dayNoon("2026-05-19"))).toContain("19 May 2026");
  });
  it("says which day when it is not today", () => {
    expect(when("2026-05-20T18:00:00-04:00", NOW)).toBe("18:00");
    expect(when("2026-05-21T00:00:00-04:00", NOW)).toBe("00:00 tomorrow");
    expect(when("2026-05-19T23:59:00-04:00", NOW)).toBe("23:59 yesterday");
    expect(when("2026-05-12T09:00:00-04:00", NOW)).toMatch(/^09:00, Tue/);
  });
  it("reads a typed time as the next one to come", () => {
    expect(toIso(nextAt("18:30", NOW)!)).toBe("2026-05-20T18:30:00-04:00");
    expect(toIso(nextAt("06:00", NOW)!)).toBe("2026-05-21T06:00:00-04:00");
    expect(toIso(nextAt("14:20", NOW)!)).toBe("2026-05-20T14:20:00-04:00");
    for (const bad of ["", "6:00", "24:00", "18:60", "noon"]) expect(nextAt(bad, NOW)).toBeNull();
  });
  it("gives an age that can be read at a glance", () => {
    expect(ago(toIso(NOW - 20_000), NOW)).toBe("20 s ago");
    expect(ago(toIso(NOW - 600_000), NOW)).toBe("10 min ago");
    expect(ago(null, NOW)).toBe("never");
  });
});

describe("words", () => {
  it("never claims certainty", () => {
    expect(chance(0)).toBe("under 1%");
    expect(chance(100)).toBe("over 99%");
    expect(chance(41.6)).toBe("42%");
    expect(chance(null)).toBe("––");
  });
  it("explains a held reading without codes", () => {
    expect(heldBack(["unconfirmed_jump", "something_new"])).toBe(
      "sudden change, waiting for a second reading, something new",
    );
  });
});

it("weighs the weather as the forecast does", () => {
  const point = (id: string, temperature_c: number, rainfall_mm_hr: number | null) => ({
    id,
    temperature_c,
    rainfall_mm_hr,
    effective_weight_percent: 50,
  });
  const weather = {
    temperature_c: 0,
    rainfall_mm_hr: 0,
    weather_aggregation: { samples: [point("a", 30, 4), point("b", 20, null)] },
  } as unknown as WeatherData;
  const weights = [
    { id: "a", name: "A", weight_percent: 60 },
    { id: "b", name: "B", weight_percent: 20 },
    { id: "silent", name: "C", weight_percent: 20 },
  ];
  const result = weigh(weather, weights)!;
  expect(result.temperature_c).toBeCloseTo(27.5);
  expect(result.rainfall_mm_hr).toBe(4); // only the point that reported rain counts
  expect(result.samples.map((item) => item.effective_weight_percent)).toEqual([75, 25]);
  expect(weigh(weather, undefined)!.temperature_c).toBe(25);
});
