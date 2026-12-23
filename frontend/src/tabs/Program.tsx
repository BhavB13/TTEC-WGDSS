import { useState, type FormEvent } from "react";

import { Mark } from "../components/Mark";
import {
  addAccount,
  backUpNow,
  changeAccount,
  getAccounts,
  getActivity,
  getProgram,
} from "../lib/api";
import { ROLE } from "../lib/me";
import { ago, dayName, when } from "../lib/time";
import type { Account, Role } from "../lib/types";
import { useFetch } from "../lib/useFetch";

const size = (bytes: number | null) =>
  bytes == null ? "––" : bytes < 1e9 ? `${Math.round(bytes / 1e6)} MB` : `${(bytes / 1e9).toFixed(1)} GB`;
const reason = (cause: unknown) => (cause instanceof Error ? cause.message : "That did not work");

export function Program({ now }: { now: number }) {
  const { data, error, reload } = useFetch(getProgram, 60_000);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  return (
    <section className="panel">
      <h2>This program</h2>
      {error ? <Mark tone="critical">{error}</Mark> : null}
      {data ? (
        <dl className="facts">
          <dt>Address for other computers</dt>
          <dd>
            {data.https_address ?? (data.installed ? "Not available" : "Only in the installed program")}
            {data.https_problem ? (
              <p>
                <Mark tone="critical">{data.https_problem}</Mark>
              </p>
            ) : null}
          </dd>
          {data.fingerprint ? (
            <>
              <dt>Certificate</dt>
              <dd>
                {data.own_certificate ? "Made by WGDSS" : "Supplied by T&TEC"}, until{" "}
                {data.certificate_expires?.slice(0, 10)}
                <br />
                <small>SHA-256 {data.fingerprint}</small>
              </dd>
            </>
          ) : null}
          <dt>Last backup</dt>
          <dd>
            {data.last_backup ? ago(data.last_backup, now) : "None yet"}
            <br />
            <small>{data.backup_folder}</small>
            {data.backup_problem ? (
              <p>
                <Mark tone="critical">{data.backup_problem}</Mark>
              </p>
            ) : null}
          </dd>
          <dt>Database</dt>
          <dd>{size(data.database_bytes)}</dd>
          <dt>Free disk space</dt>
          <dd>
            {data.low_disk ? <Mark tone="warning">{size(data.free_bytes)}</Mark> : size(data.free_bytes)}
          </dd>
          <dt>Version</dt>
          <dd>{data.version}</dd>
        </dl>
      ) : null}
      <button
        type="button"
        className="plain"
        disabled={busy}
        onClick={() => {
          setBusy(true);
          setProblem(null);
          backUpNow()
            .then(reload)
            .catch((cause: unknown) => setProblem(reason(cause)))
            .finally(() => setBusy(false));
        }}
      >
        {busy ? "Making a backup" : "Back up now"}
      </button>
      <p role="status">{problem ? <Mark tone="critical">{problem}</Mark> : null}</p>
    </section>
  );
}

export function Accounts({ now }: { now: number }) {
  const { data, error, reload } = useFetch(getAccounts);
  const activity = useFetch(getActivity);
  const [message, setMessage] = useState<{ good: boolean; text: string } | null>(null);
  const [resetting, setResetting] = useState<Account | null>(null);
  const [password, setPassword] = useState("");

  const act = (work: Promise<unknown>, text: string) =>
    work
      .then(() => {
        setMessage({ good: true, text });
        reload();
        activity.reload();
        return true;
      })
      .catch((cause: unknown) => {
        setMessage({ good: false, text: reason(cause) });
        reload();
        return false;
      });

  return (
    <section className="panel wide">
      <h2>People</h2>
      {error ? <Mark tone="critical">{error}</Mark> : null}
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Name</th>
              <th>User name</th>
              <th>Role</th>
              <th>State</th>
              <th>Password</th>
            </tr>
          </thead>
          <tbody>
            {data?.map((one) => (
              <tr key={one.id}>
                <td>{one.name}</td>
                <td>{one.username}</td>
                <td>
                  <RoleChoice
                    label={`Role of ${one.name}`}
                    value={one.role}
                    onChange={(role) =>
                      void act(changeAccount(one.id, { role }), `${one.name} is now ${ROLE[role].name}`)
                    }
                  />
                </td>
                <td>
                  <button
                    type="button"
                    className="plain"
                    onClick={() =>
                      void act(
                        changeAccount(one.id, { active: !one.active }),
                        `${one.name} is switched ${one.active ? "off" : "on"}`,
                      )
                    }
                  >
                    {one.active ? "On. Switch off" : "Off. Switch on"}
                  </button>
                </td>
                <td>
                  <button type="button" className="plain" onClick={() => setResetting(one)}>
                    Set a new one
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {resetting ? (
        <form
          className="save"
          onSubmit={(event) => {
            event.preventDefault();
            void act(
              changeAccount(resetting.id, { password }),
              `${resetting.name} has a new password`,
            ).then((good) => {
              setPassword("");
              if (good) setResetting(null);
            });
          }}
        >
          <label>
            New password for {resetting.name}
            <input
              required
              type="password"
              minLength={10}
              autoComplete="new-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          </label>
          <button type="submit">Set it</button>
          <button type="button" className="plain" onClick={() => setResetting(null)}>
            Cancel
          </button>
        </form>
      ) : null}
      <AddPerson onAdd={(body) => act(addAccount(body), `${body.name} can sign in now`)} />
      <p role="status">
        {message ? <Mark tone={message.good ? "good" : "critical"}>{message.text}</Mark> : null}
      </p>
      <details>
        <summary>What people changed</summary>
        <div className="scroll">
          <table>
            <tbody>
              {activity.data?.map((row) => (
                <tr key={`${row.at}${row.what}`}>
                  <td title={dayName(row.at)}>{when(row.at, now)}</td>
                  <td>{row.who}</td>
                  <td>{row.what}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </section>
  );
}

function RoleChoice({
  label,
  value,
  onChange,
}: {
  label: string;
  value: Role;
  onChange: (role: Role) => void;
}) {
  return (
    <select aria-label={label} value={value} onChange={(event) => onChange(event.target.value as Role)}>
      {(Object.keys(ROLE) as Role[]).map((role) => (
        <option key={role} value={role} title={ROLE[role].can}>
          {ROLE[role].name}
        </option>
      ))}
    </select>
  );
}

const EMPTY = { name: "", username: "", password: "", role: "engineer" as Role };
function AddPerson({ onAdd }: { onAdd: (body: typeof EMPTY) => Promise<boolean> }) {
  const [body, setBody] = useState(EMPTY);
  const send = async (event: FormEvent) => {
    event.preventDefault();
    if (await onAdd(body)) setBody(EMPTY);
  };
  return (
    <form className="save" onSubmit={(event) => void send(event)}>
      <label>
        Full name
        <input
          required
          maxLength={80}
          value={body.name}
          onChange={(event) => setBody({ ...body, name: event.target.value })}
        />
      </label>
      <label>
        User name
        <input
          required
          autoComplete="off"
          value={body.username}
          onChange={(event) => setBody({ ...body, username: event.target.value })}
        />
      </label>
      <label>
        First password
        <input
          required
          type="password"
          minLength={10}
          autoComplete="new-password"
          value={body.password}
          onChange={(event) => setBody({ ...body, password: event.target.value })}
        />
      </label>
      <label>
        Role
        <RoleChoice
          label="Role of the new person"
          value={body.role}
          onChange={(role) => setBody({ ...body, role })}
        />
      </label>
      <button type="submit">Add person</button>
      <small>{(Object.keys(ROLE) as Role[]).map((role) => `${ROLE[role].name} ${ROLE[role].can}`).join(". ")}.</small>
    </form>
  );
}
