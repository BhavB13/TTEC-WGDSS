import { useEffect, useRef, useState } from "react";

import { Mark } from "../components/Mark";
import { getSettings, saveSettings, testScada } from "../lib/api";
import { ago } from "../lib/time";
import type { FieldName, ScadaTest, SettingValue, SettingValues, SettingsView } from "../lib/types";
import { FIELD, FIELD_ORDER, amount } from "../lib/words";

type Kind = "text" | "number" | "percent" | "secret" | "check" | "choice";
interface Item {
  name: string;
  label: string;
  kind: Kind;
  note?: string;
  choices?: [string, string][];
  /** The stored words for ticked and not ticked, when they are not true and false. */
  words?: [string, string];
  when?: (value: (name: string) => SettingValue) => boolean;
}
const item = (name: string, label: string, kind: Kind = "text", more: Partial<Item> = {}): Item => ({
  name,
  label,
  kind,
  ...more,
});

const mode = (...modes: string[]) => ({
  when: (value: (name: string) => SettingValue) => modes.includes(String(value("SCADA_API_AUTH_MODE"))),
});
const TAGS = "SCADA_API_TAG_MAP_JSON";

const SCADA: Item[] = [
  item("SCADA_API_ENABLED", "Collect live readings", "check"),
  item("SCADA_API_URL", "Address", "text", { note: "Full address, starting with https://" }),
  item("SCADA_API_AUTH_MODE", "How WGDSS signs in to it", "choice", {
    choices: [
      ["none", "No sign-in"],
      ["bearer", "Token"],
      ["api_key", "Key in a header"],
      ["basic", "User name and password"],
    ],
  }),
  item("SCADA_API_TOKEN", "Token or key", "secret", mode("bearer", "api_key")),
  item("SCADA_API_KEY_HEADER", "Header name", "text", mode("api_key")),
  item("SCADA_API_USERNAME", "SCADA user name", "text", mode("basic")),
  item("SCADA_API_PASSWORD", "SCADA password", "secret", mode("basic")),
  item("SCADA_API_POLL_SECONDS", "Read every (seconds)", "number"),
];
const LAYOUT: Item[] = [
  item("SCADA_API_PARAM_TAGS", "Question: tags"),
  item("SCADA_API_PARAM_START", "Question: from"),
  item("SCADA_API_PARAM_END", "Question: until"),
  item("SCADA_API_PARAM_CURSOR", "Question: next page"),
  item("SCADA_API_RECORDS_PATH", "Answer: list of readings"),
  item("SCADA_API_NEXT_CURSOR_PATH", "Answer: next page"),
  item("SCADA_API_FIELD_TAG", "Reading: tag"),
  item("SCADA_API_FIELD_TIME", "Reading: time"),
  item("SCADA_API_FIELD_VALUE", "Reading: value"),
  item("SCADA_API_FIELD_QUALITY", "Reading: quality"),
  item("SCADA_API_FIELD_UNIT", "Reading: unit"),
  item("SCADA_API_GOOD_QUALITY", "Words that mean good"),
  item("SCADA_API_BAD_QUALITY", "Words that mean bad"),
  item("SCADA_API_TIMEZONE", "Time zone of times without one"),
  item("SCADA_API_CA_CERT_PATH", "Certificate file to trust", "text", {
    note: "Full path on the server, if T&TEC uses its own",
  }),
  item("SCADA_API_ALLOW_INSECURE_HTTP", "Allow an address without encryption", "check"),
];
const RULES: Item[] = [
  item("OPERATING_POLICY_STATUS", "T&TEC has confirmed the reserve target and risk levels", "check", {
    words: ["CONFIRMED", "PROTOTYPE_UNCONFIRMED"],
  }),
  item("CAPACITY_RISK_REQUIRED_RESERVE_MW", "Reserve target (MW)", "number"),
  item("CAPACITY_RISK_WATCH_PROBABILITY_THRESHOLD", "Watch from (%)", "percent"),
  item("CAPACITY_RISK_PREPARE_PROBABILITY_THRESHOLD", "Prepare from (%)", "percent"),
  item("CAPACITY_RISK_ADD_GENERATION_PROBABILITY_THRESHOLD", "Act from (%)", "percent"),
  item("CAPACITY_PLAN_SMALL_VERIFICATION_STATUS", "T&TEC has confirmed the fast-start units", "check", {
    words: ["CONFIRMED", "UNCONFIRMED"],
  }),
  item("CAPACITY_PLAN_SMALL_BLOCK_LABEL", "Fast-start units: name"),
  item("CAPACITY_PLAN_SMALL_BLOCK_CAPACITY_MW", "Fast-start units: MW each", "number"),
  item("CAPACITY_PLAN_SMALL_STARTABLE_COUNT", "Fast-start units: how many", "number"),
  item("CAPACITY_PLAN_SMALL_STARTUP_LEAD_MINUTES", "Fast-start units: minutes to start", "number"),
  item("CAPACITY_PLAN_HEAVY_VERIFICATION_STATUS", "T&TEC has confirmed the large units", "check", {
    words: ["CONFIRMED", "UNCONFIRMED"],
  }),
  item("CAPACITY_PLAN_HEAVY_BLOCKS_MW", "Large units: MW each", "text", {
    note: "Such as 60, 120. Empty means none",
  }),
  item("CAPACITY_PLAN_HEAVY_STARTUP_LEAD_MINUTES", "Large units: minutes to start", "number"),
];
const OTHER: Item[] = [
  item("OPEN_METEO_API_KEY", "Weather key (paid Open-Meteo plan)", "secret"),
  item("FORECAST_EXTRA_HOLIDAY_DATES", "Extra holidays", "text", {
    note: "Such as 2026-12-24, 2027-02-09",
  }),
  item("BACKUP_DIR", "Backup folder", "text", {
    note: "Full path. Empty means beside the database",
  }),
];

const LABELS = new Map(
  [...SCADA, ...LAYOUT, ...RULES, ...OTHER].map((one) => [one.name, one.label] as const),
);
/** The server names settings as they are stored. People know them by their label. */
const plain = (text: string) =>
  text.replace(/[A-Z]+(?:_[A-Z]+)+/g, (name) => (LABELS.has(name) ? `“${LABELS.get(name)}”` : name));

export default function Settings({ now }: { now: number }) {
  const [view, setView] = useState<SettingsView | null>(null);
  const [edits, setEdits] = useState<SettingValues>({});
  const [tags, setTags] = useState<Partial<Record<FieldName, string>>>({});
  const [busy, setBusy] = useState<"test" | "save" | null>(null);
  const [message, setMessage] = useState<{ good: boolean; text: string } | null>(null);
  const [tested, setTested] = useState<ScadaTest | null>(null);
  const alive = useRef(true);

  const load = () =>
    getSettings().then((fresh) => {
      if (!alive.current) return;
      setView(fresh);
      setEdits({});
      setTags({});
    });
  useEffect(() => {
    alive.current = true;
    load().catch((cause: Error) => setMessage({ good: false, text: cause.message }));
    return () => {
      alive.current = false;
    };
  }, []);

  if (!view)
    return (
      <section className="panel wide">
        <h2>Settings</h2>
        {message ? <Mark tone="critical">{message.text}</Mark> : <p>Loading</p>}
      </section>
    );

  const value = (name: string): SettingValue => edits[name] ?? view.values[name] ?? "";
  const change = (name: string, next: SettingValue) => {
    setTested(null);
    setMessage(null);
    setEdits((old) => {
      const rest = { ...old };
      delete rest[name];
      // Going back to what is stored is not a change. A secret always is one.
      return name in view.values && next === view.values[name] ? rest : { ...rest, [name]: next };
    });
  };
  const changes = (): SettingValues => {
    const all = { ...edits };
    if (Object.keys(tags).length) all[TAGS] = JSON.stringify({ ...view.tags, ...tags });
    return all;
  };
  const count = Object.keys(changes()).length;

  const run = async (what: "test" | "save") => {
    setBusy(what);
    setMessage(null);
    try {
      if (what === "test") {
        const all = changes();
        const about = Object.entries(all).filter(([name]) => name.startsWith("SCADA_API_"));
        setTested(await testScada(Object.fromEntries(about)));
      } else {
        const { restarting, instance } = await saveSettings(changes());
        if (restarting) {
          setMessage({ good: true, text: "Saved. WGDSS is starting again" });
          await untilBack(instance);
        }
        await load();
        setMessage({ good: true, text: "Saved and in use" });
      }
    } catch (cause) {
      setTested(null);
      setMessage({ good: false, text: cause instanceof Error ? plain(cause.message) : "Not saved" });
    } finally {
      if (alive.current) setBusy(null);
    }
  };

  const show = (items: Item[]) => (
    <div className="fields">
      {items
        .filter((one) => one.when?.(value) ?? true)
        .map((one) => (
          <Field
            key={one.name}
            item={one}
            value={value(one.name)}
            stored={view.secrets_set[one.name] ?? false}
            fixed={view.fixed.includes(one.name)}
            onChange={(next) => change(one.name, next)}
          />
        ))}
    </div>
  );

  return (
    <section className="panel wide settings-panel">
      <h2>Settings</h2>
      <form
        onInvalidCapture={(event) => {
          // The browser cannot point at a mistake inside a closed section.
          let box = (event.target as HTMLElement).closest("details");
          while (box) {
            box.open = true;
            box = box.parentElement?.closest("details") ?? null;
          }
        }}
        onSubmit={(event) => {
          event.preventDefault();
          void run("save");
        }}
      >
        <fieldset className="settings" disabled={busy !== null}>
          <details open={!view.values.SCADA_API_ENABLED}>
            <summary>SCADA connection</summary>
            <p className="why">WGDSS only reads from SCADA. It cannot send anything to it.</p>
            {show(SCADA)}
            <h3>SCADA tags</h3>
            <div className="fields">
              {FIELD_ORDER.map((name) => (
                <label key={name}>
                  {FIELD[name].name}
                  <input
                    required
                    disabled={view.fixed.includes(TAGS)}
                    value={tags[name] ?? view.tags[name]}
                    onChange={(event) => {
                      setTested(null);
                      setTags({ ...tags, [name]: event.target.value });
                    }}
                  />
                </label>
              ))}
            </div>
            <details>
              <summary>Layout of the SCADA answers</summary>
              <p className="why">
                Names used by T&TEC's API. Use dots to go deeper, such as data.items.
              </p>
              {show(LAYOUT)}
            </details>
            <button type="button" className="plain" onClick={() => void run("test")}>
              {busy === "test" ? "Asking SCADA" : "Test connection"}
            </button>
            {tested ? <Tested result={tested} now={now} /> : null}
          </details>
          <details>
            <summary>Operating rules</summary>
            {show(RULES)}
          </details>
          <details>
            <summary>Weather, holidays and backups</summary>
            {show(OTHER)}
          </details>
          <div className="buttons">
            <button type="submit" disabled={!count}>
              {busy === "save" ? "Saving" : "Save and restart WGDSS"}
            </button>
            {count ? (
              <button
                type="button"
                className="plain"
                onClick={() => {
                  setEdits({});
                  setTags({});
                  setTested(null);
                }}
              >
                Discard changes
              </button>
            ) : null}
            <small>Restarting takes about 15 seconds. Screens reconnect by themselves.</small>
          </div>
          <p role="status">
            {message ? <Mark tone={message.good ? "good" : "critical"}>{message.text}</Mark> : null}
          </p>
        </fieldset>
      </form>
    </section>
  );
}

/** Waits until a newly started WGDSS answers. The old one may still do so for a while. */
async function untilBack(before: string) {
  for (let tries = 0; tries < 80; tries += 1) {
    await new Promise((done) => setTimeout(done, 1_500));
    try {
      if ((await getSettings()).instance !== before) return;
    } catch {
      // Not back yet.
    }
  }
  throw new Error("WGDSS has not come back. Check the log on the server");
}

function Field({
  item: one,
  value,
  stored,
  fixed,
  onChange,
}: {
  item: Item;
  value: SettingValue;
  stored: boolean;
  fixed: boolean;
  onChange: (value: SettingValue) => void;
}) {
  // Numbers are kept as typed, so that a half-typed one can be corrected.
  const shown = one.kind === "percent" ? Number((Number(value) * 100).toFixed(2)) : value;
  const [text, setText] = useState(String(shown));
  const [last, setLast] = useState(value);
  if (last !== value) {
    setLast(value);
    if (Number(text) !== shown) setText(String(shown));
  }
  const note = fixed ? "Set on the server computer" : one.note;
  if (one.kind === "check") {
    const [on, off] = one.words ?? [true, false];
    return (
      <label className="tick">
        <input
          type="checkbox"
          disabled={fixed}
          checked={value === on}
          onChange={(event) => onChange(event.target.checked ? on : off)}
        />
        {one.label}
      </label>
    );
  }
  return (
    <label>
      {one.label}
      {one.kind === "choice" ? (
        <select
          disabled={fixed}
          value={String(value)}
          onChange={(event) => onChange(event.target.value)}
        >
          {one.choices!.map(([id, name]) => (
            <option key={id} value={id}>
              {name}
            </option>
          ))}
        </select>
      ) : one.kind === "secret" ? (
        <input
          type="password"
          autoComplete="off"
          disabled={fixed}
          placeholder={stored ? "Stored. Type to replace" : "Not set"}
          value={String(value)}
          onChange={(event) => onChange(event.target.value)}
        />
      ) : one.kind === "text" ? (
        <input disabled={fixed} value={String(value)} onChange={(event) => onChange(event.target.value)} />
      ) : (
        <input
          type="number"
          step="any"
          required
          disabled={fixed}
          value={text}
          onChange={(event) => {
            setText(event.target.value);
            const number = event.target.valueAsNumber;
            if (!Number.isNaN(number)) {
              const next = one.kind === "percent" ? number / 100 : number;
              setLast(next);
              onChange(next);
            }
          }}
        />
      )}
      {note ? <small>{note}</small> : null}
    </label>
  );
}

function Tested({ result, now }: { result: ScadaTest; now: number }) {
  const missing = result.fields.filter((one) => !one.readings).length;
  return (
    <div role="status">
      <p>
        {missing ? (
          <Mark tone="warning">
            SCADA answered, but {missing} of {result.fields.length} tags had no readings in the last
            hour
          </Mark>
        ) : (
          <Mark tone="good">SCADA answered with readings for every tag</Mark>
        )}
      </p>
      {result.simulated ? <Mark tone="warning">This is the WGDSS simulator, not T&TEC</Mark> : null}
      <table>
        <tbody>
          {result.fields.map((one) => (
            <tr key={one.field}>
              <td>{FIELD[one.field].name}</td>
              <td>{one.readings} readings in the last hour</td>
              <td>
                {one.newest_at
                  ? `${amount(one.newest_value, FIELD[one.field].unit)} ${FIELD[one.field].unit}, ${ago(one.newest_at, now)}`
                  : "Nothing"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {result.malformed ? <p>{result.malformed} records could not be read. Check the layout.</p> : null}
      {result.other_tags.length ? <p>Also received: {result.other_tags.join(", ")}</p> : null}
    </div>
  );
}
