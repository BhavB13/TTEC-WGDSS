import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { AccountMenu, Gate, PasswordAgain } from "./components/Access";
import { savePlan, signedOut } from "./lib/api";
import { useMe } from "./lib/me";
import type { SettingsView } from "./lib/types";
import Settings from "./tabs/Settings";

type Answer = [number, unknown];
let answers: Record<string, Answer>;
let asked: { path: string; method: string; body: unknown }[];

beforeEach(() => {
  answers = {};
  asked = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init: RequestInit = {}) => {
      const path = url.replace("/api/v1", "");
      const method = init.method ?? "GET";
      asked.push({ path, method, body: init.body ? JSON.parse(String(init.body)) : null });
      const answer = answers[`${method} ${path}`];
      if (!answer) throw new TypeError("no contact");
      return new Response(JSON.stringify(answer[1]), { status: answer[0] });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

const BOSS = { username: "boss", name: "The Boss", role: "admin", allowed: "admin" };
const state = (more: object) => [200, { setup_needed: false, setup_here: false, person: null, ...more }] as Answer;
const gate = () =>
  render(
    <Gate>
      <p>Grid picture</p>
    </Gate>,
  );

it("shows nothing before signing in, and says when the password is wrong", async () => {
  answers["GET /access/state"] = state({});
  answers["POST /access/sign-in"] = [401, { detail: "The user name or password is wrong" }];
  gate();
  await userEvent.type(await screen.findByLabelText("User name"), "boss");
  await userEvent.type(screen.getByLabelText("Password"), "wrong words");
  await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
  expect(await screen.findByText("The user name or password is wrong")).toBeInTheDocument();
  expect(screen.queryByText("Grid picture")).toBeNull();
  answers["POST /access/sign-in"] = [200, BOSS];
  await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
  expect(await screen.findByText("Grid picture")).toBeInTheDocument();
});

it("hides the picture as soon as the server ends the sign-in", async () => {
  answers["GET /access/state"] = state({ person: BOSS });
  gate();
  expect(await screen.findByText("Grid picture")).toBeInTheDocument();
  act(signedOut);
  expect(screen.queryByText("Grid picture")).toBeNull();
  expect(screen.getByText(/Your sign-in has ended/)).toBeInTheDocument();
});

it("makes the first administrator only on the server itself", async () => {
  answers["GET /access/state"] = state({ setup_needed: true });
  const { unmount } = gate();
  expect(await screen.findByText(/on the computer it is installed on/)).toBeInTheDocument();
  expect(screen.queryByRole("button")).toBeNull();
  unmount();

  answers["GET /access/state"] = state({ setup_needed: true, setup_here: true });
  answers["POST /access/setup"] = [200, BOSS];
  gate();
  await userEvent.type(await screen.findByLabelText("Full name"), "The Boss");
  await userEvent.type(screen.getByLabelText("User name"), "boss");
  await userEvent.type(screen.getByLabelText(/^Password, at least/), "correct horse");
  await userEvent.type(screen.getByLabelText("Password again"), "correct house");
  await userEvent.click(screen.getByRole("button", { name: "Make this account" }));
  expect(await screen.findByText("The two passwords differ")).toBeInTheDocument();
  expect(asked.some((item) => item.path === "/access/setup")).toBe(false);
  await userEvent.clear(screen.getByLabelText("Password again"));
  await userEvent.type(screen.getByLabelText("Password again"), "correct horse");
  await userEvent.click(screen.getByRole("button", { name: "Make this account" }));
  expect(await screen.findByText("Grid picture")).toBeInTheDocument();
});

it("never says someone is signed out when the server did not hear it", async () => {
  answers["GET /access/state"] = state({ person: BOSS });
  render(
    <Gate>
      <AccountMenu />
    </Gate>,
  );
  await userEvent.click(await screen.findByText("The Boss"));
  await userEvent.click(await screen.findByText("Sign out"));
  expect(await screen.findByText(/You are still signed in/)).toBeInTheDocument();
  expect(screen.queryByLabelText("User name")).toBeNull();
  answers["POST /access/sign-out"] = [200, null];
  await userEvent.click(screen.getByText("Sign out"));
  expect(await screen.findByLabelText("User name")).toBeInTheDocument();
});

function Draft() {
  const { me } = useMe();
  return (
    <>
      <input aria-label="Draft" />
      {me.allowed === me.role ? null : <PasswordAgain why="To share" />}
    </>
  );
}

it("asks for the password when the server refuses, and keeps the draft", async () => {
  answers["GET /access/state"] = state({ person: BOSS });
  answers["POST /plan"] = [403, { detail: "Enter your password again to do that" }];
  render(
    <Gate>
      <Draft />
    </Gate>,
  );
  await userEvent.type(await screen.findByLabelText("Draft"), "2 units at 18:00");
  expect(screen.queryByText(/To share/)).toBeNull();
  answers["GET /access/state"] = state({ person: { ...BOSS, allowed: "viewer" } });
  await act(() => savePlan({ replaces: 0, actions: [], note: "" }).catch(() => undefined));
  expect(await screen.findByText(/To share/)).toBeInTheDocument();
  expect(screen.getByLabelText("Draft")).toHaveValue("2 units at 18:00");
});

it("does not hand an unfinished plan to someone else", async () => {
  answers["GET /access/state"] = state({ person: BOSS });
  answers["POST /plan"] = [403, { detail: "no" }];
  render(
    <Gate>
      <Draft />
    </Gate>,
  );
  await userEvent.type(await screen.findByLabelText("Draft"), "2 units at 18:00");
  // Another tab of the same browser signed in as another person.
  answers["GET /access/state"] = state({ person: { ...BOSS, username: "other" } });
  await act(() => savePlan({ replaces: 0, actions: [], note: "" }).catch(() => undefined));
  await waitFor(() => expect(screen.getByLabelText("Draft")).toHaveValue(""));
});

const VIEW: SettingsView = {
  values: {
    SCADA_API_ENABLED: false,
    SCADA_API_URL: "",
    SCADA_API_AUTH_MODE: "none",
    CAPACITY_RISK_WATCH_PROBABILITY_THRESHOLD: 0.2,
    OPERATING_POLICY_STATUS: "PROTOTYPE_UNCONFIRMED",
    CAPACITY_RISK_REQUIRED_RESERVE_MW: 30,
    SCADA_API_POLL_SECONDS: 60,
    CAPACITY_RISK_PREPARE_PROBABILITY_THRESHOLD: 0.5,
    CAPACITY_RISK_ADD_GENERATION_PROBABILITY_THRESHOLD: 0.8,
    CAPACITY_PLAN_SMALL_BLOCK_CAPACITY_MW: 15,
    CAPACITY_PLAN_SMALL_STARTABLE_COUNT: 3,
    CAPACITY_PLAN_SMALL_STARTUP_LEAD_MINUTES: 20,
    CAPACITY_PLAN_HEAVY_STARTUP_LEAD_MINUTES: 60,
  },
  instance: "first",
  secrets_set: { SCADA_API_TOKEN: true },
  fixed: ["CAPACITY_RISK_REQUIRED_RESERVE_MW"],
  tags: {
    current_demand_mw: "A",
    spinning_reserve_mw: "B",
    online_capacity_mw: "C",
    available_capacity_mw: "D",
    temperature_c: "E",
  },
};

it("tests and saves only what was changed", async () => {
  answers["GET /admin/settings"] = [200, VIEW];
  answers["POST /admin/settings/test-scada"] = [422, { detail: "SCADA API answered HTTP 401" }];
  answers["PUT /admin/settings"] = [200, { instance: "second", changed: ["x"], restarting: false }];
  render(<Settings now={Date.now()} />);
  await userEvent.type(await screen.findByLabelText(/^Address/), "https://scada.example/r");
  await userEvent.selectOptions(screen.getByLabelText("How WGDSS signs in to it"), "bearer");
  const token = screen.getByLabelText("Token or key");
  expect(token).toHaveAttribute("placeholder", "Stored. Type to replace");
  await userEvent.type(token, "abc");
  await userEvent.type(screen.getByLabelText("System demand"), "2");
  await userEvent.click(screen.getByText("Operating rules"));
  const watch = screen.getByLabelText("Watch from (%)");
  await userEvent.clear(watch);
  await userEvent.type(watch, "15.5");
  expect(screen.getByLabelText(/^Reserve target/)).toBeDisabled();
  await userEvent.click(screen.getByLabelText(/T&TEC has confirmed the reserve target/));

  const scada = {
    SCADA_API_URL: "https://scada.example/r",
    SCADA_API_AUTH_MODE: "bearer",
    SCADA_API_TOKEN: "abc",
    SCADA_API_TAG_MAP_JSON: JSON.stringify({ ...VIEW.tags, current_demand_mw: "A2" }),
  };
  await userEvent.click(screen.getByRole("button", { name: "Test connection" }));
  expect(await screen.findByText("SCADA API answered HTTP 401")).toBeInTheDocument();
  expect(asked.at(-1)!.body).toEqual({ changes: scada });

  await userEvent.click(screen.getByRole("button", { name: "Save and restart WGDSS" }));
  await waitFor(() => expect(screen.getByText("Saved and in use")).toBeInTheDocument());
  expect(asked.find((item) => item.method === "PUT")!.body).toEqual({
    changes: {
      ...scada,
      CAPACITY_RISK_WATCH_PROBABILITY_THRESHOLD: 0.155,
      OPERATING_POLICY_STATUS: "CONFIRMED",
    },
  });
});

it("waits for the new WGDSS, not an answer from the old one", async () => {
  answers["GET /admin/settings"] = [200, VIEW];
  answers["PUT /admin/settings"] = [200, { instance: "second", changed: ["x"], restarting: true }];
  render(<Settings now={Date.now()} />);
  await userEvent.type(await screen.findByLabelText(/^Address/), "https://scada.example/r");
  await userEvent.click(screen.getByRole("button", { name: "Save and restart WGDSS" }));
  // Someone else restarted WGDSS since this page was opened, and that one still answers.
  answers["GET /admin/settings"] = [200, { ...VIEW, instance: "second" }];
  const reads = () => asked.filter((item) => item.method === "GET").length;
  await waitFor(() => expect(reads()).toBeGreaterThan(2), { timeout: 5_000 });
  expect(screen.queryByText("Saved and in use")).toBeNull();
  answers["GET /admin/settings"] = [200, { ...VIEW, instance: "third" }];
  expect(await screen.findByText("Saved and in use", {}, { timeout: 5_000 })).toBeInTheDocument();
}, 15_000);
