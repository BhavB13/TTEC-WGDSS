// T&TEC works in Trinidad time whatever the computer is set to. Trinidad is
// always four hours behind UTC, with no daylight saving.
const ZONE = "America/Port_of_Spain";
const OFFSET_MS = -4 * 3_600_000;
export const HOUR_MS = 3_600_000;

const make = (options: Intl.DateTimeFormatOptions) => {
  const format = new Intl.DateTimeFormat("en-GB", { timeZone: ZONE, ...options });
  return (at: string | number) => format.format(new Date(at));
};

/** 24-hour clock, as used in control rooms. */
export const clock = make({ hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
export const clockSeconds = make({
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
  hourCycle: "h23",
});
export const dayName = make({ weekday: "long", day: "numeric", month: "long", year: "numeric" });
export const shortDay = make({ weekday: "short", day: "numeric", month: "short" });

/** "2026-05-20" in Trinidad. */
export const dayKey = (at: number) => new Date(at + OFFSET_MS).toISOString().slice(0, 10);
export const dayStart = (day: string) => Date.parse(`${day}T00:00:00-04:00`);
export const dayNoon = (day: string) => dayStart(day) + 12 * HOUR_MS;
export const toIso = (at: number) => `${new Date(at + OFFSET_MS).toISOString().slice(0, 19)}-04:00`;

/** "18:00", or "18:00 tomorrow" when it is not today. */
export function when(at: string, now: number): string {
  const days = Math.round((dayStart(dayKey(Date.parse(at))) - dayStart(dayKey(now))) / 86_400_000);
  if (days === 0) return clock(at);
  if (days === 1) return `${clock(at)} tomorrow`;
  if (days === -1) return `${clock(at)} yesterday`;
  return `${clock(at)}, ${shortDay(at)}`;
}

export function ago(at: string | null, now: number): string {
  if (!at) return "never";
  const seconds = Math.max(0, Math.round((now - Date.parse(at)) / 1000));
  if (seconds < 90) return `${seconds} s ago`;
  if (seconds < 5400) return `${Math.round(seconds / 60)} min ago`;
  if (seconds < 172_800) return `${Math.round(seconds / 3600)} h ago`;
  return `${Math.round(seconds / 86_400)} days ago`;
}

/** The next time the clock shows "HH:MM", at most a day ahead. */
export function nextAt(text: string, now: number): number | null {
  const match = /^([01]\d|2[0-3]):([0-5]\d)$/.exec(text);
  if (!match) return null;
  const at = dayStart(dayKey(now)) + (Number(match[1]) * 60 + Number(match[2])) * 60_000;
  // The current minute still counts as now.
  return at < now - 60_000 ? at + 86_400_000 : at;
}
