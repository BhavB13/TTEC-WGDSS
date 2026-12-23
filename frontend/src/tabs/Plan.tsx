import { useEffect, useMemo, useState } from "react";

import DemandChart from "../components/DemandChart";
import { Mark, RiskMark } from "../components/Mark";
import { ApiError, savePlan, testPlan } from "../lib/api";
import { chartHours } from "../lib/chartHours";
import { HOUR_MS, clock, nextAt, toIso, when } from "../lib/time";
import type { ActionView, Overview, PlanInput, PlanTest } from "../lib/types";
import { ACTION, RISK, chance, mw, reachable } from "../lib/words";

interface Row extends PlanInput {
  key: number;
  /** What is typed, which may not be a time yet. */
  text: string;
}

const RETEST_LIMIT_MS = 4_000;
let nextKey = 1;
const rowsOf = (actions: Pick<ActionView, "block_id" | "units" | "start_at">[]): Row[] =>
  actions.map((item) => ({
    key: nextKey++,
    block_id: item.block_id,
    units: item.units,
    start_at: item.start_at,
    text: clock(item.start_at),
  }));

export default function Plan({
  overview,
  now,
  offline,
}: {
  overview: Overview;
  now: number;
  offline: boolean;
}) {
  const { plan, suggestion, blocks, forecast } = overview;
  // Nothing typed here is ever replaced by an update from the server.
  const [draft, setDraft] = useState<{ base: number; rows: Row[] } | null>(null);
  const [result, setResult] = useState<PlanTest | null>(null);
  const [testProblem, setTestProblem] = useState<string | null>(null);
  const [author, setAuthor] = useState(() => localStorage.getItem("wgdss-name") ?? "");
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<{ good: boolean; text: string } | null>(null);

  const rows = draft?.rows ?? [];
  const broken = rows.some((row) => nextAt(row.text, now) === null);
  const inputs = useMemo<PlanInput[]>(
    () => (draft?.rows ?? []).map(({ block_id, units, start_at }) => ({ block_id, units, start_at })),
    [draft],
  );
  const base = draft?.base ?? plan.version;
  // Everything on the server that can change the answer, including time passing.
  const basis = JSON.stringify([
    forecast.made_at,
    overview.fields.online_capacity_mw,
    overview.fields.available_capacity_mw,
    overview.risk_as_of,
    overview.risk_reason,
    plan.version,
    Math.floor(now / 60_000),
  ]);
  const paused = offline ? "No contact with the WGDSS server" : overview.risk_reason;

  useEffect(() => {
    if (!draft || broken || paused) {
      setResult(null);
      setTestProblem(draft && paused ? paused : null);
      return;
    }
    const abort = new AbortController();
    // The last answer stays only while a new one is on its way.
    const expire = window.setTimeout(() => setResult(null), RETEST_LIMIT_MS);
    const timer = window.setTimeout(() => {
      testPlan(inputs, base, abort.signal)
        .then((value) => {
          window.clearTimeout(expire);
          setResult(value);
          setTestProblem(null);
        })
        .catch((cause: unknown) => {
          if (abort.signal.aborted) return;
          setResult(null);
          setTestProblem(cause instanceof Error ? cause.message : "Could not test this plan");
        });
    }, 350);
    return () => {
      window.clearTimeout(timer);
      window.clearTimeout(expire);
      abort.abort();
    };
  }, [draft, inputs, base, broken, basis, paused]);
  // An answer about a different plan is no answer.
  useEffect(() => setResult(null), [inputs]);

  const edit = (change: (rows: Row[]) => Row[], from?: Row[]) => {
    setMessage(null);
    setDraft((old) => ({
      base: old?.base ?? plan.version,
      rows: change(from ?? old?.rows ?? rowsOf(plan.actions)),
    }));
  };
  const change = (key: number, part: Partial<Row>) =>
    edit((all) => all.map((row) => (row.key === key ? { ...row, ...part } : row)));
  const add = () => {
    const at = toIso(Math.ceil((now + 300_000) / 300_000) * 300_000);
    edit((all) => [...all, ...rowsOf([{ block_id: blocks[0].id, units: 1, start_at: at }])]);
  };
  const stop = () => {
    setDraft(null);
    setTestProblem(null);
    setMessage(null);
  };

  const save = async () => {
    setSaving(true);
    try {
      const { version } = await savePlan({ replaces: base, actions: inputs, author, note });
      localStorage.setItem("wgdss-name", author);
      setNote("");
      setDraft(null);
      setMessage({ good: true, text: `Plan ${version} is now the shared plan on every screen` });
    } catch (cause) {
      const text = cause instanceof Error ? cause.message : "The plan was not saved";
      setMessage({
        good: false,
        text: cause instanceof ApiError && cause.status === 409 ? `Not saved. ${text}` : text,
      });
    } finally {
      setSaving(false);
    }
  };

  const changedElsewhere = draft !== null && plan.version !== draft.base;
  const tested = new Map((result?.hours ?? []).map((hour) => [hour.hour, hour]));
  const hours = chartHours(forecast.hours).map((hour) => {
    if (!draft) return hour;
    const mine = tested.get(hour.hour);
    return { ...hour, planned_limit_mw: mine ? hour.expected_mw + mine.margin_mw : null };
  });
  const later = reachable(forecast.hours, overview.helped_from);
  const early = draft ? overview.early_risk_hours : overview.too_late_hours;
  const start = Math.floor(now / HOUR_MS) * HOUR_MS;
  const after = draft ? result?.highest_chance_percent : plan.highest_chance_percent;
  const short = draft ? result?.short_by_mw : plan.short_by_mw;
  const problems = draft ? (result?.problems ?? []) : plan.problems;
  const label = (id: string) => blocks.find((block) => block.id === id)?.label ?? id;

  return (
    <fieldset className="plan" disabled={saving}>
      <section className="panel">
        <h2>What WGDSS suggests</h2>
        {!suggestion.available ? (
          <p className="why">{suggestion.reason}</p>
        ) : !suggestion.needed ? (
          <p>Nothing needs to start in the next 24 hours.</p>
        ) : suggestion.actions.length ? (
          <>
            <ul className="steps">
              {suggestion.actions.map((item) => (
                <li key={item.block_id}>
                  <b>
                    {item.units} × {item.label}
                  </b>{" "}
                  ({mw(item.total_mw)} MW). Start by <b>{when(item.start_at, now)}</b>, online{" "}
                  {when(item.online_at, now)}.
                </li>
              ))}
            </ul>
            <p>
              Highest chance of cutting into the reserve falls from{" "}
              {chance(suggestion.highest_chance_before_percent)} to{" "}
              <b>{chance(suggestion.highest_chance_after_percent)}</b>.
            </p>
            {suggestion.short_by_mw > 0 ? (
              <Mark tone="critical">Still {mw(suggestion.short_by_mw)} MW short at the worst hour</Mark>
            ) : null}
            <button
              type="button"
              className="plain"
              onClick={() => edit(() => rowsOf(suggestion.actions), [])}
            >
              Copy into my plan
            </button>
          </>
        ) : (
          <p>
            <Mark tone="critical">{suggestion.reason}</Mark>
          </p>
        )}
        {overview.rules_confirmed ? null : (
          <p className="why">
            Reserve target, risk levels, unit sizes and start times are placeholders until T&TEC
            confirms them.
          </p>
        )}
      </section>

      <section className="panel">
        <h2>{draft ? "My plan (not shared yet)" : "Shared plan"}</h2>
        {changedElsewhere ? (
          <p className="notice">
            <Mark tone="warning">
              {plan.author ?? "Someone"} shared plan {plan.version} while you were editing
            </Mark>
            <button type="button" className="plain" onClick={stop}>
              Show theirs
            </button>
            <button
              type="button"
              className="plain"
              onClick={() => setDraft({ base: plan.version, rows })}
            >
              Keep mine to replace it
            </button>
          </p>
        ) : null}
        {draft ? (
          <table className="edit">
            <thead>
              <tr>
                <th>Block</th>
                <th>Units</th>
                <th>Start at</th>
                <th>Online</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {rows.map((row, index) => {
                const block = blocks.find((item) => item.id === row.block_id);
                const valid = nextAt(row.text, now) !== null;
                return (
                  <tr key={row.key}>
                    <td>
                      <select
                        aria-label={`Block ${index + 1}`}
                        value={row.block_id}
                        onChange={(event) => change(row.key, { block_id: event.target.value, units: 1 })}
                      >
                        {blocks.map((item) => (
                          <option key={item.id} value={item.id}>
                            {item.label}, {mw(item.unit_mw)} MW
                          </option>
                        ))}
                      </select>
                    </td>
                    <td>
                      <select
                        aria-label={`Units ${index + 1}`}
                        value={row.units}
                        onChange={(event) => change(row.key, { units: Number(event.target.value) })}
                      >
                        {Array.from({ length: block?.available_units ?? 1 }, (_, n) => (
                          <option key={n + 1}>{n + 1}</option>
                        ))}
                      </select>
                    </td>
                    <td>
                      <input
                        aria-label={`Start time ${index + 1}, 24-hour`}
                        aria-invalid={!valid}
                        value={row.text}
                        size={5}
                        maxLength={5}
                        placeholder="18:30"
                        onChange={(event) => {
                          const at = nextAt(event.target.value, now);
                          change(row.key, {
                            text: event.target.value,
                            ...(at === null ? {} : { start_at: toIso(at) }),
                          });
                        }}
                      />
                      {valid ? (
                        when(row.start_at, now).includes("tomorrow") && <small> tomorrow</small>
                      ) : (
                        <small> Use 24-hour time, like 18:30</small>
                      )}
                    </td>
                    <td>
                      {valid && block
                        ? when(toIso(Date.parse(row.start_at) + block.lead_minutes * 60_000), now)
                        : "––"}
                    </td>
                    <td>
                      <button
                        type="button"
                        className="plain"
                        onClick={() => edit((all) => all.filter((item) => item.key !== row.key))}
                      >
                        Remove
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        ) : plan.actions.length ? (
          <table>
            <thead>
              <tr>
                <th>Block</th>
                <th>Total</th>
                <th>Start</th>
                <th>Online</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {plan.actions.map((item, index) => (
                <tr key={index}>
                  <td>
                    {item.units} × {label(item.block_id)}
                  </td>
                  <td>{mw(item.total_mw)} MW</td>
                  <td>{when(item.start_at, now)}</td>
                  <td>{when(item.online_at, now)}</td>
                  <td>
                    {item.status === "CHECK" ? (
                      <Mark tone="warning">{ACTION.CHECK}</Mark>
                    ) : (
                      ACTION[item.status]
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <p>No starts are planned.</p>
        )}
        {!draft && plan.saved_at ? (
          <p className="why">
            Plan {plan.version}, shared by {plan.author || "someone"} at {when(plan.saved_at, now)}.
            {plan.note ? ` “${plan.note}”` : ""}
          </p>
        ) : null}
        {problems.map((text) => (
          <p key={text}>
            <Mark tone="warning">{text}</Mark>
          </p>
        ))}
        {draft && testProblem ? (
          <p>
            <Mark tone="warning">{testProblem}</Mark>
          </p>
        ) : null}
        <p className="buttons">
          <button type="button" className="plain" onClick={add} disabled={!blocks.length}>
            {draft || plan.actions.length ? "Add a start" : "Make a plan"}
          </button>
          {draft ? (
            <button type="button" className="plain" onClick={stop}>
              Discard my changes
            </button>
          ) : plan.actions.length ? (
            <button type="button" className="plain" onClick={() => edit((all) => all)}>
              Change this plan
            </button>
          ) : null}
        </p>
        {draft ? (
          <form
            className="save"
            onSubmit={(event) => {
              event.preventDefault();
              void save();
            }}
          >
            <label>
              Your name or shift
              <input
                required
                maxLength={80}
                value={author}
                onChange={(event) => setAuthor(event.target.value)}
              />
            </label>
            <label>
              Note (optional)
              <input maxLength={500} value={note} onChange={(event) => setNote(event.target.value)} />
            </label>
            <button type="submit" disabled={saving || broken || offline || changedElsewhere}>
              {saving ? "Sharing" : "Share this plan"}
            </button>
          </form>
        ) : null}
        <p role="status">
          {message ? <Mark tone={message.good ? "good" : "critical"}>{message.text}</Mark> : null}
        </p>
        <p className="why">Sharing a plan only shows it on every WGDSS screen. It starts nothing.</p>
      </section>

      <section className="panel wide">
        <h2>Effect on the next 24 hours</h2>
        <div className="compare">
          <div>
            <span className="label">If nothing starts</span>
            <b>{chance(suggestion.highest_chance_before_percent)}</b>
            <RiskMark risk={worstRisk(later.map((hour) => hour.risk))} />
          </div>
          <div>
            <span className="label">{draft ? "With my plan" : "With the shared plan"}</span>
            <b>{chance(after)}</b>
            <RiskMark
              risk={worstRisk(
                draft
                  ? later.map((hour) => tested.get(hour.hour)?.risk ?? null)
                  : later.map((hour) => hour.planned_risk),
              )}
            />
          </div>
          <p>
            Highest chance in any hour of cutting into the {mw(overview.reserve_target_mw)} MW
            reserve{overview.early_risk_hours.length ? ", leaving out hours too soon for a new start" : ""}
            .{" "}
            {early.length ? `Reserve is also at risk ${early.map((hour) => when(hour, now)).join(", ")}. ` : ""}
            {short ? `Still ${mw(short)} MW short of the ${RISK.WATCH.word} level at the worst hour.` : ""}
          </p>
        </div>
        <DemandChart
          label="Demand forecast against the demand limit, with and without the plan"
          actual={[]}
          hours={hours}
          from={start}
          to={start + 25 * HOUR_MS}
          marker={{ at: now, label: "Now" }}
        />
      </section>
    </fieldset>
  );
}

function worstRisk(risks: (keyof typeof RISK | null)[]) {
  const order = ["ACT", "PREPARE", "WATCH", "NORMAL"] as const;
  return order.find((risk) => risks.includes(risk)) ?? null;
}
