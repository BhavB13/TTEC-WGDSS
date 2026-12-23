import { Suspense, lazy, useEffect, useState } from "react";

import { AccountMenu, Gate } from "./components/Access";
import { Mark } from "./components/Mark";
import StatusBar from "./components/StatusBar";
import { ThemeContext, type Theme } from "./lib/theme";
import { useLive } from "./lib/useLive";
import Forecast from "./tabs/Forecast";
import History from "./tabs/History";
import Now from "./tabs/Now";
import Plan from "./tabs/Plan";
import System from "./tabs/System";

const MapTab = lazy(() => import("./tabs/MapTab"));

const TABS = [
  ["now", "Now"],
  ["map", "Map"],
  ["forecast", "Forecast"],
  ["plan", "Generation plan"],
  ["history", "History"],
  ["system", "System"],
] as const;
type Tab = (typeof TABS)[number][0];

const fromAddress = (): Tab =>
  TABS.find(([id]) => id === window.location.hash.slice(1))?.[0] ?? "now";

export default function App() {
  return (
    <Gate>
      <Screens />
    </Gate>
  );
}

export function Screens() {
  const live = useLive();
  const { overview, problem, now } = live;
  const [tab, setTab] = useState<Tab>(fromAddress);
  const [planOpened, setPlanOpened] = useState(tab === "plan");
  if (tab === "plan" && !planOpened) setPlanOpened(true);
  const [theme, setTheme] = useState<Theme>(() =>
    localStorage.getItem("wgdss-theme") === "light" ? "light" : "dark",
  );
  document.documentElement.dataset.theme = theme;

  useEffect(() => {
    const follow = () => setTab(fromAddress());
    window.addEventListener("hashchange", follow);
    return () => window.removeEventListener("hashchange", follow);
  }, []);
  const open = (next: Tab) => {
    window.location.hash = next;
    setTab(next);
  };

  const needsData = tab === "now" || tab === "forecast" || tab === "plan";
  return (
    <ThemeContext.Provider value={theme}>
      <div className="app">
        <StatusBar overview={overview} problem={problem} now={now} />
        {problem ? (
          <div className="alert" role="alert">
            <Mark tone="critical">{problem}. The figures shown may be out of date.</Mark>
          </div>
        ) : null}
        {overview?.simulated ? (
          <div className="alert soft">
            <Mark tone="warning">Test data from the WGDSS simulator. These are not real readings.</Mark>
          </div>
        ) : null}
        <nav aria-label="Main">
          {TABS.map(([id, name]) => (
            <button
              key={id}
              type="button"
              aria-current={tab === id ? "page" : undefined}
              onClick={() => open(id)}
            >
              {name}
            </button>
          ))}
          <span className="spacer" />
          <button
            type="button"
            className="plain"
            onClick={() => {
              const next = theme === "dark" ? "light" : "dark";
              localStorage.setItem("wgdss-theme", next);
              setTheme(next);
            }}
          >
            {theme === "dark" ? "Light screen" : "Dark screen"}
          </button>
          <AccountMenu />
        </nav>
        <main data-tab={tab}>
          {needsData && !overview ? (
            <section className="panel">Waiting for the WGDSS server</section>
          ) : tab === "now" ? (
            <Now overview={overview!} now={now} problem={problem} onOpen={open} />
          ) : tab === "forecast" ? (
            <Forecast overview={overview!} now={now} />
          ) : tab === "map" ? (
            <Suspense fallback={<section className="panel">Loading the map</section>}>
              <MapTab />
            </Suspense>
          ) : tab === "history" ? (
            <History suggested={overview?.replay_day ?? null} now={now} />
          ) : tab === "system" ? (
            <System overview={overview} now={now} />
          ) : null}
          {/* Kept in place while other tabs are open, so a half-made plan is not lost. */}
          {overview ? (
            <div hidden={tab !== "plan"} className="keep">
              {planOpened ? <Plan overview={overview} now={now} offline={Boolean(problem)} /> : null}
            </div>
          ) : null}
        </main>
      </div>
    </ThemeContext.Provider>
  );
}
