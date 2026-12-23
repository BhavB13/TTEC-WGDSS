import { useCallback, useEffect, useState } from "react";

/** Loads now, then again every `everyMs`. Keeps the last good answer. */
export function useFetch<T>(load: () => Promise<T>, everyMs?: number) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [round, setRound] = useState(0);

  useEffect(() => {
    let current = true;
    const run = () =>
      load()
        .then((value) => {
          if (!current) return;
          setData(value);
          setError(null);
        })
        .catch((cause: unknown) => {
          if (current) setError(cause instanceof Error ? cause.message : "Could not load");
        });
    void run();
    const timer = everyMs ? window.setInterval(() => void run(), everyMs) : undefined;
    return () => {
      current = false;
      window.clearInterval(timer);
    };
  }, [load, everyMs, round]);

  return { data, error, reload: useCallback(() => setRound((value) => value + 1), []) };
}
