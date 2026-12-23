import { useEffect, useRef, useState } from "react";

import { API, getAccess, signedOut } from "./api";
import type { Overview } from "./types";

const REOPEN_MS = 3_000;

/** The server speaks at least every 10 seconds, so this long means trouble. */
export const SILENCE_MS = 25_000;

export interface Live {
  overview: Overview | null;
  /** Why the figures on screen can no longer be trusted, if they cannot. */
  problem: string | null;
  /** Server time now, so ages are right even if this computer's clock is not. */
  now: number;
}

interface Message {
  server_time: string;
  overview?: Overview;
  problem?: string;
}

export function useLive(): Live {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [serverProblem, setServerProblem] = useState<string | null>(null);
  const [now, setNow] = useState(() => Date.now());
  const [silent, setSilent] = useState(false);
  const heard = useRef(performance.now());
  const offset = useRef(0);

  useEffect(() => {
    let source: EventSource | undefined;
    let opened = 0;
    let again: number | undefined;
    let done = false;

    const receive = (event: Event) => {
      const message = JSON.parse((event as MessageEvent<string>).data) as Message;
      heard.current = performance.now();
      offset.current = Date.parse(message.server_time) - Date.now();
      setSilent(false);
      setNow(Date.now() + offset.current);
      if (event.type === "overview" && message.overview) {
        setOverview(message.overview);
        setServerProblem(null);
      } else if (event.type === "problem") {
        setServerProblem(message.problem ?? "WGDSS has a problem");
      }
    };
    const reopenSoon = () => {
      if (done) return;
      window.clearTimeout(again);
      again = window.setTimeout(() => {
        getAccess()
          .then((access) => (access.person ? open() : signedOut()))
          .catch(reopenSoon);
      }, REOPEN_MS);
    };
    const open = () => {
      if (done) return;
      opened = performance.now();
      source?.close();
      source = new EventSource(`${API}/live/stream`);
      for (const name of ["overview", "problem", "beat"]) source.addEventListener(name, receive);
      source.addEventListener("signed_out", signedOut);
      source.addEventListener("error", (event) => {
        // Closed for good: refused, or the server is starting again.
        if ((event.target as EventSource).readyState === 2) reopenSoon();
      });
    };
    open();
    const timer = window.setInterval(() => {
      setNow(Date.now() + offset.current);
      const quiet = performance.now() - heard.current;
      setSilent(quiet > SILENCE_MS);
      // A connection can die without an error. Start a new one.
      if (quiet > SILENCE_MS && performance.now() - opened > SILENCE_MS) {
        open();
      }
    }, 1000);
    return () => {
      window.clearInterval(timer);
      done = true;
      window.clearTimeout(again);
      source?.close();
    };
  }, []);

  return {
    overview,
    problem: silent ? "This screen has lost contact with the WGDSS server" : serverProblem,
    now,
  };
}
