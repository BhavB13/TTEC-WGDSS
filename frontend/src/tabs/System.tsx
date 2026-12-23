import { useState } from "react";

import { PasswordAgain } from "../components/Access";
import { Mark } from "../components/Mark";
import { getModel, getTelemetry, importReadings } from "../lib/api";
import { useMe } from "../lib/me";
import { ago, dayName, when } from "../lib/time";
import type { Overview } from "../lib/types";
import { useFetch } from "../lib/useFetch";
import { FIELD, STATE, amount, heldBack } from "../lib/words";
import { Accounts, Program } from "./Program";
import Settings from "./Settings";

export default function System({ overview, now }: { overview: Overview | null; now: number }) {
  const { data: scada, error, reload } = useFetch(getTelemetry, 10_000);
  const { data: model, error: modelError } = useFetch(getModel, 60_000);
  const collector = scada?.collector;
  const { me } = useMe();
  return (
    <div className={collector && !collector.enabled ? "system new" : "system"}>
      <section className="panel wide">
        <h2>SCADA connection</h2>
        {error ? <Mark tone="critical">{error}</Mark> : null}
        {collector ? (
          <p>
            {!collector.enabled ? (
              <Mark tone="critical">Not set up yet. WGDSS has no SCADA address</Mark>
            ) : collector.consecutive_failures ? (
              <Mark tone="critical">
                {collector.consecutive_failures} failed attempts. {collector.last_error}
              </Mark>
            ) : collector.last_success_at ? (
              <Mark tone="good">Working. Last answer {ago(collector.last_success_at, now)}</Mark>
            ) : (
              <Mark tone="quiet">Connecting</Mark>
            )}
          </p>
        ) : null}
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Reading</th>
                <th>SCADA tag</th>
                <th>Now</th>
                <th>Age</th>
                <th>State</th>
                <th>Accepted</th>
                <th>Rejected</th>
              </tr>
            </thead>
            <tbody>
              {scada?.fields.map((item) => (
                <tr key={item.field}>
                  <td>{FIELD[item.field].name}</td>
                  <td>{item.tag}</td>
                  <td>
                    {amount(item.value, FIELD[item.field].unit)} {FIELD[item.field].unit}
                  </td>
                  <td>{item.observed_at ? ago(item.observed_at, now) : "––"}</td>
                  <td>
                    {item.held_back.length ? (
                      <Mark tone="warning">New reading held: {heldBack(item.held_back)}</Mark>
                    ) : item.observed_at ? (
                      <Mark tone={STATE[item.state].tone}>
                        {item.state === "REPLAY" ? "Too old" : STATE[item.state].word}
                      </Mark>
                    ) : (
                      <Mark tone="critical">No reading</Mark>
                    )}
                  </td>
                  <td>{item.accepted_readings.toLocaleString("en-US")}</td>
                  <td>{item.rejected_readings.toLocaleString("en-US")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {scada && collector?.enabled ? (
          <p className="why">
            {scada.missing_demand_hours_24h.length
              ? `Demand is missing for ${scada.missing_demand_hours_24h.length} of the last 24 hours. WGDSS keeps asking for them.`
              : "No demand hours are missing in the last day."}
            {collector?.malformed_records
              ? ` ${collector.malformed_records} records could not be read.`
              : ""}
            {collector?.unknown_tags ? ` ${collector.unknown_tags} records had tags WGDSS does not use.` : ""}
          </p>
        ) : null}
      </section>

      <section className="panel">
        <h2>Forecast model</h2>
        {modelError ? <Mark tone="critical">{modelError}</Mark> : null}
        {model ? (
          model.available ? (
            <dl className="facts">
              <dt>Learned from</dt>
              <dd>
                {model.trained_from ? dayName(model.trained_from) : "––"} to{" "}
                {model.trained_through ? dayName(model.trained_through) : "––"}
              </dd>
              <dt>Uses weather</dt>
              <dd>{model.uses_weather ? "Yes" : "No"}</dd>
              <dt>Weather updated</dt>
              <dd>{ago(model.weather_updated_at, now)}</dd>
              <dt>Map weights</dt>
              <dd>
                {model.weight_source === "learned" ? "Learned from past demand" : "Set by hand"}.{" "}
                {model.weight_reason}
              </dd>
              <dt>Version</dt>
              <dd>{model.version}</dd>
            </dl>
          ) : (
            <p>{model.reason}</p>
          )
        ) : null}
        {model?.training_now ? <Mark tone="quiet">Learning from new data now</Mark> : null}
        {[model?.training_problem, model?.weather_problem].map((text) =>
          text ? (
            <p key={text}>
              <Mark tone="warning">{text}</Mark>
            </p>
          ) : null,
        )}
      </section>

      <section className="panel">
        <h2>Operating rules</h2>
        <p>
          {overview?.rules_confirmed ? (
            <Mark tone="good">Confirmed by T&TEC</Mark>
          ) : (
            <Mark tone="warning">Placeholders. T&TEC has not confirmed them</Mark>
          )}
        </p>
        <dl className="facts">
          <dt>Reserve target</dt>
          <dd>{overview ? `${overview.reserve_target_mw} MW` : "––"}</dd>
          {overview?.blocks.map((block) => (
            <div key={block.id} className="pair">
              <dt>{block.label}</dt>
              <dd>
                {block.available_units} × {block.unit_mw} MW, {block.lead_minutes} min to start
              </dd>
            </div>
          ))}
        </dl>
      </section>

      {me.role !== "admin" ? null : me.allowed !== "admin" ? (
        <section className="panel wide">
          <h2>Settings and people</h2>
          <PasswordAgain why="To see these, enter your password" />
        </section>
      ) : (
        <>
          <Program now={now} />
          <Settings now={now} />
          <Accounts now={now} />
          <Import now={now} onDone={reload} />
        </>
      )}
    </div>
  );
}

function Import({ now, onDone }: { now: number; onDone: () => void }) {
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState<{ good: boolean; lines: string[] } | null>(null);
  const send = async (file: File) => {
    setBusy(true);
    setDone(null);
    try {
      const result = await importReadings(file);
      setDone({
        good: true,
        lines: [
          `${result.files} files read, from ${when(result.first_hour, now)} to ${when(result.last_hour, now)}`,
          ...Object.entries(result.hours_added).map(
            ([name, count]) => `${FIELD[name as keyof typeof FIELD].name}: ${count} new hours`,
          ),
          ...result.notes,
        ],
      });
      onDone();
    } catch (cause) {
      setDone({ good: false, lines: [cause instanceof Error ? cause.message : "Nothing was added"] });
    } finally {
      setBusy(false);
    }
  };
  return (
    <section className="panel wide">
      <h2>Add older SCADA exports</h2>
      <p>
        Choose a trend export (CSV), or a ZIP of several. WGDSS checks each row and uses it for
        replay and for training. Hours already collected live are never replaced.
      </p>
      <input
        type="file"
        aria-label="SCADA export file"
        accept=".csv,.zip"
        disabled={busy}
        onChange={(event) => {
          const file = event.target.files?.[0];
          event.target.value = "";
          if (file) void send(file);
        }}
      />
      <div role="status">
        {busy ? "Reading the file" : null}
        {done ? <Mark tone={done.good ? "good" : "critical"}>{done.lines[0]}</Mark> : null}
        {done?.lines.slice(1).map((line) => <p key={line}>{line}</p>)}
      </div>
    </section>
  );
}
