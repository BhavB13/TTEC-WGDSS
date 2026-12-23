import { useState } from "react";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { Screens } from "./App";
import { MeContext } from "./lib/me";
import { SILENCE_MS } from "./lib/useLive";
import type { Me, Overview } from "./lib/types";
import { toIso } from "./lib/time";
import { NOW, hourAt, makeHour, makeOverview, riskyOverview, suggestedStart } from "./test/overview";

class FakeStream {
  static all: FakeStream[] = [];
  listeners: Record<string, (event: Event) => void> = {};
  closed = false;
  constructor(readonly url: string) {
    FakeStream.all.push(this);
  }
  addEventListener(name: string, listener: (event: Event) => void) {
    this.listeners[name] = listener;
  }
  close() {
    this.closed = true;
  }
}

const send = (name: string, body: object, at = NOW) =>
  act(() => {
    FakeStream.all
      .at(-1)!
      .listeners[name](
        new MessageEvent(name, { data: JSON.stringify({ server_time: toIso(at), ...body }) }),
      );
  });
const show = (overview: Overview) => send("overview", { overview });

const ENGINEER: Me = { username: "eng", name: "Shift Engineer", role: "engineer", allowed: "engineer" };
const start = (me: Me = ENGINEER) =>
  render(
    <MeContext.Provider value={{ me, setMe: vi.fn() }}>
      <Screens />
    </MeContext.Provider>,
  );

const answers: Record<string, unknown> = {};
const asked: { path: string; body: unknown }[] = [];

beforeEach(() => {
  FakeStream.all = [];
  asked.length = 0;
  vi.stubGlobal("EventSource", FakeStream);
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      const path = url.replace("/api/v1", "").split("?")[0];
      asked.push({ path, body: typeof init?.body === "string" ? JSON.parse(init.body) : null });
      const answer = answers[path];
      if (answer === undefined) return new Response("{}", { status: 503 });
      if (answer instanceof Response) return answer.clone();
      return new Response(JSON.stringify(answer));
    }),
  );
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  for (const key of Object.keys(answers)) delete answers[key];
});

const bar = () => within(screen.getByRole("banner"));
const open = (name: string) => userEvent.click(screen.getByRole("button", { name }));

it("answers the five questions on every tab", async () => {
  start();
  show(makeOverview());
  for (const tab of ["Now", "Forecast", "Generation plan", "History", "System"]) {
    await open(tab);
    expect(bar().getByText("Live")).toBeInTheDocument();
    expect(bar().getByText("1,012")).toBeInTheDocument();
    expect(bar().getByText("88")).toBeInTheDocument();
    expect(bar().getByText("18:00, likely 980–1,030")).toBeInTheDocument();
    expect(bar().getByText("Normal")).toBeInTheDocument();
  }
});

it("says what is wrong, when, and what would help", () => {
  start();
  show(riskyOverview());
  expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(
    "Reserve is likely to run short from 18:00.",
  );
  expect(
    screen.getByText(/Starting 2 × Small fast-start set by 17:40 would bring it to 9%/),
  ).toBeInTheDocument();
  expect(bar().getByText("72% at 18:00")).toBeInTheDocument();
});

it("does not promise that a start can save the hour already under way", () => {
  const overview = makeOverview({ early_risk_hours: [hourAt(0)], too_late_hours: [hourAt(0)] });
  overview.forecast.hours[0] = makeHour(0, 99.6);
  start();
  show(overview);
  expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Reserve is at risk now");
  expect(screen.queryByText("Enough capacity for the next 24 hours.")).toBeNull();
});

it("never leaves old figures looking current when the server goes quiet", () => {
  vi.useFakeTimers({ now: NOW });
  start();
  show(makeOverview());
  act(() => void vi.advanceTimersByTime(SILENCE_MS - 2000));
  send("beat", {}, NOW + SILENCE_MS - 2000);
  act(() => void vi.advanceTimersByTime(SILENCE_MS - 2000));
  expect(screen.queryByRole("alert")).toBeNull();
  act(() => void vi.advanceTimersByTime(4000));
  expect(screen.getByRole("alert")).toHaveTextContent("lost contact");
  expect(bar().getByText("No contact")).toBeInTheDocument();
  expect(bar().getByText("Not known")).toBeInTheDocument();
  expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Do not use this page yet.");
  // It opens a fresh connection by itself and recovers.
  expect(FakeStream.all).toHaveLength(2);
  expect(FakeStream.all[0].closed).toBe(true);
  show(makeOverview());
  expect(screen.queryByRole("alert")).toBeNull();
});

it("uses the server's clock for ages, not the computer's", () => {
  start();
  show(makeOverview()); // this test runs long after NOW
  expect(bar().getByText("Demand read 20 s ago")).toBeInTheDocument();
  expect(bar().getByText("14:20:00")).toBeInTheDocument();
});

it("does not call a late reading current", () => {
  const overview = makeOverview({ state: "DELAYED" });
  for (const name of ["current_demand_mw", "spinning_reserve_mw"] as const)
    overview.fields[name] = {
      ...overview.fields[name],
      state: "DELAYED",
      observed_at: toIso(NOW - 300_000),
    };
  start();
  show(overview);
  expect(bar().getByText("Read 5 min ago")).toBeInTheDocument();
  expect(bar().getByText("Target 30 MW, 5 min ago")).toBeInTheDocument();
  expect(bar().queryByText("Now")).toBeNull();
});

it("offers the last complete day when SCADA stops, clearly marked as replay", async () => {
  answers["/history/days"] = [
    { day: "2026-05-18", hours: 24 },
    { day: "2026-05-19", hours: 24 },
  ];
  answers["/history/days/2026-05-18"] = {
    day: "2026-05-18",
    fields: {
      current_demand_mw: {
        detail: "minutes",
        points: [
          { at: "2026-05-18T11:50:00-04:00", value: 1201 },
          { at: "2026-05-18T19:00:00-04:00", value: 1310 },
        ],
        highest: { at: "2026-05-18T19:00:00-04:00", value: 1310 },
      },
    },
    hourly_demand: [{ at: "2026-05-18T12:00:00-04:00", value: 1200 }],
    forecasts: [
      {
        made_at: "2026-05-18T11:05:00-04:00",
        weather_used: true,
        hours: [
          { at: "2026-05-18T12:00:00-04:00", expected_mw: 1210, lower_mw: 1190, upper_mw: 1230 },
        ],
      },
    ],
    plans: [],
  };
  const down = makeOverview({ state: "REPLAY", replay_day: "2026-05-18", scada_problem: "No answer" });
  down.suggestion = { ...down.suggestion, available: false, reason: "SCADA is down" };
  start();
  show(down);
  expect(bar().getByText("SCADA down")).toBeInTheDocument();
  expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Nothing on this page is live");
  await open("Look at the last complete day");
  expect(await screen.findByText("REPLAY")).toBeInTheDocument();
  expect(screen.getByText(/Monday,? 18 May 2026. This is not live/)).toBeInTheDocument();
  expect(await screen.findByText(/forecast at 11:05/)).toBeInTheDocument();
  expect(screen.getAllByText("1,201")).toHaveLength(2); // the reading, and the highest so far
  // Nothing from later in the day is given away until it is asked for.
  expect(screen.queryByText("1,310")).toBeNull();
  expect(screen.getByText(/None of its hours had finished/)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("checkbox", { name: /Show what happened after/ }));
  expect(screen.getByText("1,310")).toBeInTheDocument();
  expect(screen.getByText(/off by 10 MW on average/)).toBeInTheDocument();
  // An hour later there is no recent reading, so none is shown.
  fireEvent.change(screen.getByRole("slider"), {
    target: { value: String(Date.parse("2026-05-18T13:00:00-04:00")) },
  });
  expect(screen.queryByText("1,201")).toBeNull();
});

it("tests a plan as it is edited, and shares it against the version it began from", async () => {
  answers["/plan/test"] = {
    simulated: false,
    actions: [],
    hours: [],
    highest_chance_percent: 6,
    short_by_mw: 0,
    problems: [],
  };
  answers["/plan"] = { version: 4 };
  start();
  show(riskyOverview());
  await open("Generation plan");
  await open("Copy into my plan");
  const time = screen.getByRole("textbox", { name: /Start time 1/ });
  await userEvent.clear(time);
  await userEvent.type(time, "17:3");
  expect(screen.getByRole("button", { name: "Share this plan" })).toBeDisabled();
  await userEvent.type(time, "0");
  expect(await screen.findByText("6%")).toBeInTheDocument();
  const sent = { block_id: "small-fast-start", units: 2, start_at: "2026-05-20T17:30:00-04:00" };
  expect(asked.filter((item) => item.path === "/plan/test").at(-1)!.body).toEqual({
    actions: [sent],
    replaces: 3,
  });
  // Updates and other tabs do not disturb what has been typed.
  show(riskyOverview());
  await open("Now");
  await open("Generation plan");
  expect(screen.getByRole("textbox", { name: /Start time 1/ })).toHaveValue("17:30");
  await open("Share this plan");
  expect(await screen.findByText(/Plan 4 is now the shared plan/)).toBeInTheDocument();
  expect(asked.at(-1)!.body).toEqual({ replaces: 3, actions: [sent], note: "" });
});

const editing = async () => {
  answers["/plan/test"] = {
    simulated: false,
    actions: [],
    hours: [],
    highest_chance_percent: 6,
    short_by_mw: 0,
    problems: [],
  };
  start();
  show(riskyOverview());
  await open("Generation plan");
  await open("Copy into my plan");
  expect(await screen.findByText("6%")).toBeInTheDocument();
};
const tests = () => asked.filter((item) => item.path === "/plan/test").length;

it("tests a plan again when available capacity changes", async () => {
  await editing();
  const before = tests();
  const less = riskyOverview();
  less.fields.available_capacity_mw = { ...less.fields.available_capacity_mw, value: 1100 };
  answers["/plan/test"] = { ...(answers["/plan/test"] as object), highest_chance_percent: 72.4 };
  show(less);
  await waitFor(() => expect(tests()).toBe(before + 1));
  await waitFor(() => expect(screen.queryByText("6%")).toBeNull());
});

it("drops a plan's result at once when risk is paused", async () => {
  await editing();
  show(riskyOverview({ risk_reason: "A capacity reading is not confirmed yet" }));
  expect(screen.queryByText("6%")).toBeNull();
  expect(screen.getByText("A capacity reading is not confirmed yet")).toBeInTheDocument();
});

it("cannot be edited while it is being shared", async () => {
  await editing();
  let finish = (_: Response) => {};
  vi.mocked(fetch).mockImplementationOnce(() => new Promise((done) => (finish = done)));
  await open("Share this plan");
  expect(screen.getByRole("textbox", { name: /Start time 1/ })).toBeDisabled();
  expect(screen.getByRole("button", { name: "Copy into my plan" })).toBeDisabled();
  finish(new Response(JSON.stringify({ version: 4 })));
  expect(await screen.findByText(/Plan 4 is now the shared plan/)).toBeInTheDocument();
});

it("never shows simulator readings as live, even without contact", () => {
  vi.useFakeTimers({ now: NOW });
  start();
  show(makeOverview({ simulated: true }));
  expect(bar().queryByText("Live")).toBeNull();
  expect(bar().getByText("Test data")).toBeInTheDocument();
  act(() => void vi.advanceTimersByTime(SILENCE_MS + 2000));
  expect(screen.getByRole("alert")).toBeInTheDocument();
  expect(screen.getByText(/These are not real readings/)).toBeInTheDocument();
  expect(bar().getByText(/Simulator, not real/)).toBeInTheDocument();
});

it("says when safety depends on units that are still starting", () => {
  start();
  show(makeOverview({ early_risk_hours: [hourAt(1)], helped_from: hourAt(2) }));
  expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(
    "Starts already under way are needed to keep the reserve from 15:00.",
  );
});

it("does not overwrite a plan that someone else shared meanwhile", async () => {
  start();
  show(riskyOverview());
  await open("Generation plan");
  await open("Copy into my plan");
  const theirs = riskyOverview();
  theirs.plan = { ...theirs.plan, version: 4, author: "Shift B", actions: [suggestedStart] };
  show(theirs);
  expect(screen.getByText(/Shift B shared plan 4 while you were editing/)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Share this plan" })).toBeDisabled();
  await open("Show theirs");
  expect(screen.getByText("2 × Small fast-start set", { selector: "td" })).toBeInTheDocument();
});

it("reports an import in plain words", async () => {
  answers["/telemetry/import"] = {
    files: 2,
    first_hour: "2026-06-01T00:00:00-04:00",
    last_hour: "2026-06-30T23:00:00-04:00",
    hours_added: { current_demand_mw: 720 },
    notes: ["3 rows skipped not marked good"],
  };
  start({ ...ENGINEER, role: "admin", allowed: "admin" });
  show(makeOverview());
  await open("System");
  await userEvent.upload(screen.getByLabelText("SCADA export file"), new File(["x"], "june.csv"));
  await waitFor(() => expect(screen.getByText("System demand: 720 new hours")).toBeInTheDocument());
  answers["/telemetry/import"] = new Response(
    JSON.stringify({ detail: "The ZIP is damaged or has a password" }),
    { status: 422 },
  );
  await userEvent.upload(screen.getByLabelText("SCADA export file"), new File(["x"], "june.zip"));
  expect(await screen.findByText("The ZIP is damaged or has a password")).toBeInTheDocument();
});

it("lets a viewer test a plan but not share it", async () => {
  start({ ...ENGINEER, role: "viewer", allowed: "viewer" });
  show(riskyOverview());
  await open("Generation plan");
  await open("Copy into my plan");
  expect(screen.queryByRole("button", { name: "Share this plan" })).toBeNull();
  expect(screen.getByText(/can test a plan but not share one/)).toBeInTheDocument();
});

it("asks for the password after a shift and keeps the half-made plan", async () => {
  answers["/access/sign-in"] = ENGINEER;
  function Shift() {
    const [me, setMe] = useState<Me | null>({ ...ENGINEER, allowed: "viewer" });
    return (
      <MeContext.Provider value={{ me: me!, setMe }}>
        <Screens />
      </MeContext.Provider>
    );
  }
  render(<Shift />);
  show(riskyOverview());
  await open("Generation plan");
  await open("Copy into my plan");
  expect(screen.queryByRole("button", { name: "Share this plan" })).toBeNull();
  await userEvent.type(screen.getByLabelText(/To share this plan, enter your password/), "secret words");
  await open("Continue");
  expect(await screen.findByRole("button", { name: "Share this plan" })).toBeInTheDocument();
  expect(screen.getByRole("textbox", { name: /Start time 1/ })).toBeInTheDocument();
  expect(asked.find((item) => item.path === "/access/sign-in")!.body).toEqual({
    username: "eng",
    password: "secret words",
  });
});

it("shows settings and people only to an administrator", async () => {
  start();
  show(makeOverview());
  await open("System");
  expect(screen.queryByRole("heading", { name: "Settings" })).toBeNull();
  expect(screen.queryByRole("heading", { name: "People" })).toBeNull();
  expect(asked.some((item) => item.path.startsWith("/admin"))).toBe(false);
});
