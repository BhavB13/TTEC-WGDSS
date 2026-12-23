import { Fragment, useEffect, useState, type FormEvent, type ReactNode } from "react";

import { REFUSED, SIGNED_OUT, changePassword, getAccess, setUp, signIn, signOut } from "../lib/api";
import { MeContext, ROLE, useMe } from "../lib/me";
import type { AccessState, Me } from "../lib/types";
import { Mark } from "./Mark";

const RETRY_MS = 3_000;
const MIN_PASSWORD = 10;
/** What a person may do shrinks after a shift, also on a screen nobody touches. */
const REFRESH_MS = 60_000;

/** Shows the screens only to someone who has signed in. */
export function Gate({ children }: { children: ReactNode }) {
  const [access, setAccess] = useState<AccessState | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [ended, setEnded] = useState(false);
  const [round, setRound] = useState(0);

  useEffect(() => {
    let timer: number | undefined;
    let current = true;
    getAccess()
      .then((state) => {
        if (!current) return;
        setAccess(state);
        setProblem(null);
        // Set up on the server itself: look again until that is done.
        if (state.setup_needed && !state.setup_here)
          timer = window.setTimeout(() => setRound((value) => value + 1), RETRY_MS);
      })
      .catch(() => {
        if (!current) return;
        setProblem("No answer from the WGDSS server. Trying again");
        timer = window.setTimeout(() => setRound((value) => value + 1), RETRY_MS);
      });
    return () => {
      current = false;
      window.clearTimeout(timer);
    };
  }, [round]);

  const setMe = (person: Me | null) =>
    setAccess({ setup_needed: false, setup_here: false, person });
  useEffect(() => {
    const end = () => {
      setEnded(true);
      setMe(null);
    };
    window.addEventListener(SIGNED_OUT, end);
    return () => window.removeEventListener(SIGNED_OUT, end);
  }, []);

  const present = Boolean(access?.person);
  useEffect(() => {
    if (!present) return;
    let current = true;
    let latest = 0;
    const refresh = () => {
      const mine = (latest += 1);
      getAccess()
        .then(({ person }) => {
          if (!current || mine !== latest) return;
          if (!person) setEnded(true);
          setMe(person);
        })
        .catch(() => undefined); // the top bar already says that contact is lost
    };
    const timer = window.setInterval(refresh, REFRESH_MS);
    window.addEventListener(REFUSED, refresh);
    return () => {
      current = false;
      window.clearInterval(timer);
      window.removeEventListener(REFUSED, refresh);
    };
  }, [present]);

  if (access?.person)
    return (
      <MeContext.Provider value={{ me: access.person, setMe }}>
        {/* Someone else starts afresh, not with another person's unfinished plan. */}
        <Fragment key={access.person.username}>{children}</Fragment>
      </MeContext.Provider>
    );
  return (
    <main className="gate">
      <section className="panel">
        <p className="label">T&TEC decision support</p>
        <h1>WGDSS</h1>
        {problem ? (
          <Mark tone="critical">{problem}</Mark>
        ) : !access ? (
          <p>Connecting</p>
        ) : access.setup_here ? (
          <SetUp onDone={setMe} />
        ) : access.setup_needed ? (
          <p>
            WGDSS is not set up yet. Open it on the computer it is installed on, and make the first
            administrator there.
          </p>
        ) : (
          <SignIn ended={ended} onDone={setMe} />
        )}
      </section>
    </main>
  );
}

function useSend(work: () => Promise<void>) {
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const send = (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setProblem(null);
    work()
      .catch((cause: unknown) =>
        setProblem(cause instanceof Error ? cause.message : "That did not work"),
      )
      .finally(() => setBusy(false));
  };
  return { busy, problem, send };
}

function SignIn({ ended, onDone }: { ended: boolean; onDone: (me: Me) => void }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const { busy, problem, send } = useSend(async () => onDone(await signIn(username, password)));
  return (
    <form className="fields" onSubmit={send}>
      {ended && !problem ? <p>Your sign-in has ended. Sign in again.</p> : null}
      <label>
        User name
        <input
          autoFocus
          required
          autoComplete="username"
          value={username}
          onChange={(event) => setUsername(event.target.value)}
        />
      </label>
      <label>
        Password
        <input
          required
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
        />
      </label>
      <div role="alert">{problem ? <Mark tone="critical">{problem}</Mark> : null}</div>
      <button type="submit" disabled={busy}>
        {busy ? "Checking" : "Sign in"}
      </button>
    </form>
  );
}

function SetUp({ onDone }: { onDone: (me: Me) => void }) {
  const [name, setName] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [again, setAgain] = useState("");
  const { busy, problem, send } = useSend(async () => {
    if (password !== again) throw new Error("The two passwords differ");
    onDone(await setUp(username, name, password));
    window.location.hash = "system";
  });
  return (
    <form className="fields" onSubmit={send}>
      <p>Make the first administrator. Other computers can connect after this.</p>
      <label>
        Full name
        <input autoFocus required value={name} onChange={(event) => setName(event.target.value)} />
      </label>
      <label>
        User name
        <input
          required
          autoComplete="username"
          value={username}
          onChange={(event) => setUsername(event.target.value)}
        />
      </label>
      <label>
        Password, at least {MIN_PASSWORD} characters
        <input
          required
          type="password"
          minLength={MIN_PASSWORD}
          autoComplete="new-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
        />
      </label>
      <label>
        Password again
        <input
          required
          type="password"
          autoComplete="new-password"
          value={again}
          onChange={(event) => setAgain(event.target.value)}
        />
      </label>
      <div role="alert">{problem ? <Mark tone="critical">{problem}</Mark> : null}</div>
      <button type="submit" disabled={busy}>
        {busy ? "Setting up" : "Make this account"}
      </button>
    </form>
  );
}

/** After a shift a screen can only look. This gives the rest back. */
export function PasswordAgain({ why }: { why: string }) {
  const { me, setMe } = useMe();
  const [password, setPassword] = useState("");
  const { busy, problem, send } = useSend(async () => setMe(await signIn(me.username, password)));
  return (
    <form className="save" onSubmit={send}>
      <label>
        {why}, {me.name}
        <input
          required
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
        />
      </label>
      <button type="submit" disabled={busy}>
        Continue
      </button>
      <div role="alert">{problem ? <Mark tone="critical">{problem}</Mark> : null}</div>
    </form>
  );
}

export function AccountMenu() {
  const { me, setMe } = useMe();
  const [open, setOpen] = useState(false);
  const [changing, setChanging] = useState(false);
  const leaving = useSend(async () => {
    try {
      await signOut();
    } catch {
      throw new Error(
        "You are still signed in, because the WGDSS server did not answer. Try again before you leave",
      );
    }
    setMe(null);
  });
  return (
    <details className="menu" onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary>{me.name}</summary>
      <div className="panel" hidden={!open}>
        <p>
          <b>{ROLE[me.role].name}</b>
          <br />
          <small>{ROLE[me.role].can}</small>
        </p>
        {open && me.allowed !== me.role ? <PasswordAgain why="Password" /> : null}
        {changing ? (
          <NewPassword onDone={() => setChanging(false)} />
        ) : (
          <button type="button" className="plain" onClick={() => setChanging(true)}>
            Change my password
          </button>
        )}
        <form onSubmit={leaving.send}>
          <button type="submit" className="plain" disabled={leaving.busy}>
            Sign out
          </button>
          <div role="alert">
            {leaving.problem ? <Mark tone="critical">{leaving.problem}</Mark> : null}
          </div>
        </form>
      </div>
    </details>
  );
}

function NewPassword({ onDone }: { onDone: () => void }) {
  const [old, setOld] = useState("");
  const [fresh, setFresh] = useState("");
  const { busy, problem, send } = useSend(async () => {
    await changePassword(old, fresh);
    onDone();
  });
  return (
    <form className="fields" onSubmit={send}>
      <label>
        Current password
        <input
          required
          type="password"
          autoComplete="current-password"
          value={old}
          onChange={(event) => setOld(event.target.value)}
        />
      </label>
      <label>
        New password, at least {MIN_PASSWORD} characters
        <input
          required
          type="password"
          minLength={MIN_PASSWORD}
          autoComplete="new-password"
          value={fresh}
          onChange={(event) => setFresh(event.target.value)}
        />
      </label>
      <div role="alert">{problem ? <Mark tone="critical">{problem}</Mark> : null}</div>
      <button type="submit" disabled={busy}>
        Change it
      </button>
    </form>
  );
}
