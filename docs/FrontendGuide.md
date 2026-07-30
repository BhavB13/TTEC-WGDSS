# Frontend Guide

## 1. Purpose

The WGDSS frontend presents weather, grid, forecast, risk, and advisory data.

It supports control-room review.

It is not an operational control interface.

## 2. Technology

The version source is `frontend/package.json`.

| Technology | Current package |
| --- | --- |
| React | `react` 18.3 |
| TypeScript | `typescript` 5.5 |
| Build tool | Vite 6.4 |
| CSS framework | Tailwind CSS 3.4 |
| Map | Leaflet 1.9 and React-Leaflet 4.2 |
| Charts | Chart.js 4.5 and react-chartjs-2 5.3 |
| Unit test runner | Vitest 3.2 |
| Component test library | Testing Library |

Use `package-lock.json` as the frontend dependency lock.

## 3. Entry Points

| File | Purpose |
| --- | --- |
| `frontend/index.html` | Vite HTML entry |
| `frontend/src/main.tsx` | React root and global CSS import |
| `frontend/src/index.css` | Theme, responsive shell, map controls, and transitions |
| `frontend/src/pages/Dashboard.tsx` | Main state, refresh, tabs, and workspace composition |
| `frontend/src/services/api.ts` | Typed HTTP client |
| `frontend/src/types/dashboard.ts` | Dashboard API types |
| `frontend/src/types/liveScadaExperiment.ts` | Experiment API types |
| `frontend/src/types/storm.ts` | Storm API types |

Vite uses the automatic React JSX runtime.

## 4. Page Structure

The application has one routed page.

`Dashboard.tsx` provides these workspaces:

| Workspace | Main purpose |
| --- | --- |
| Operator Overview | Current decision summary |
| Grid Operations | Aggregate grid values and optional unit rows |
| Weather | Current or replay weather and six-hour outlook |
| Demand Forecast | Full-day and direct-horizon demand evidence |
| Risk Gauge | Generation-need probability and risk drivers |
| Operational Guidance | Aggregate capacity-plan evaluation |
| Analytics | Historical, calibration, and model evidence |
| Live SCADA Test | Isolated upload and frozen-model experiment |

The active tab is React component state.

It does not persist after a page reload.

## 5. Application Shell

The shell contains:

1. Header.
2. Weather map.
3. Date and mode evidence.
4. Tab bar.
5. Replay controls when replay is active.
6. One active workspace.

The map remains in the left column at desktop widths.

The workspace uses the remaining width.

At widths below 1280 pixels, the layout permits page scrolling.

At widths of 1280 pixels or more, the layout uses the viewport height and
internal panel overflow.

The main CSS classes are:

- `.dashboard-shell-grid`.
- `.dashboard-map-column`.
- `.dashboard-workspace`.
- `.workspace-page`.
- `.mode-bar`.
- `.chart-series-controls`.

## 6. Main Components

| Component | Purpose |
| --- | --- |
| `Header.tsx` | Application identity, source states, refresh warning, and updated time |
| `DayNavigationBar.tsx` | Available June date selection and provenance |
| `ReplayControlBar.tsx` | Play, pause, step, reset, rate, and operational time |
| `WeatherMap.tsx` | Map, weather imagery, samples, storms, and infrastructure |
| `WindFlowLayer.tsx` | Animated wind particles |
| `CurrentConditions.tsx` | Current weather and source badges |
| `DemandForecastChart.tsx` | Compact demand forecast chart |
| `ReplayLoadChart.tsx` | Observed demand, prior forecasts, future demand, TRA, uncertainty, and temperature |
| `RiskTimelineChart.tsx` | Demand, TRA, reserve, and plan trajectory |
| `ProbabilityGauge.tsx` | Generation-need probability |
| `RecommendationCard.tsx` | Compatibility recommendation display |
| `HistoricalDemandChart.tsx` | Monthly historical demand |
| `SelectedDayChart.tsx` | Selected-day demand, TRA, and spin |
| `ScenarioComparisonChart.tsx` | Calibration scenario comparison |
| `LiveScadaTest.tsx` | Isolated upload, holdout, forecast, risk, and report |

Some legacy components remain.

Do not remove them without confirming their imports and tests.

## 7. API Dependencies

`frontend/src/services/api.ts` uses these versioned routes:

| Route | Frontend use |
| --- | --- |
| `GET /api/v1/dashboard/snapshot` | Main dashboard snapshot |
| `GET /api/v1/weather/current` | Live weather test and map samples |
| `GET /api/v1/weather/forecast?days=2` | Live weather outlook |
| `GET /api/v1/storm/tracking` | Storm layer |
| `POST /api/v1/replay/control` | Replay controls |
| `POST /api/v1/capacity-plan/evaluate` | Stateless aggregate what-if plan |
| `GET /api/v1/experiments/live-scada-snapshot/status` | Experiment availability |
| `GET /api/v1/experiments/live-scada-snapshot/sessions/latest` | Latest experiment |
| `POST /api/v1/experiments/live-scada-snapshot/sessions/run` | Configured-source experiment |
| `POST /api/v1/experiments/live-scada-snapshot/sessions/upload` | Uploaded snapshot experiment |

The Vite development server proxies `/api` to:

```text
http://127.0.0.1:8000
```

`VITE_API_BASE_URL` can select a separate API origin.

Do not put a secret in a `VITE_*` value.

## 8. Snapshot Refresh

The dashboard performs:

- One forced request during initial load.
- A five-second refresh during replay.
- A five-minute refresh outside replay.

The first successful response becomes the active snapshot.

During a background failure, the dashboard keeps the last successful
snapshot.

The header shows:

```text
Refresh delayed - showing last successful snapshot
```

The browser does not become the source of truth.

## 9. Loading States

The initial dashboard request shows a shell and skeleton content.

The Live SCADA Test shows a processing state.

The live weather test has:

- Idle.
- Loading.
- Ready.
- Error.

The capacity-plan evaluation has a separate busy state.

Controls disable actions while their related request is active.

## 10. Error States

An initial dashboard failure shows:

- An unavailable status.
- The request error.
- A Retry button.

A background refresh failure does not remove the current snapshot.

A live weather failure stays inside the Weather workspace.

A capacity-plan failure stays inside Operational Guidance.

An experiment failure stays inside the Live SCADA Test.

The API client:

- Uses a 20-second default timeout.
- Uses a 90-second experiment timeout.
- Reads FastAPI `detail` messages.
- Rejects non-success status codes.

## 11. Stale-Data Indicators

The header uses `data_quality` to show:

- Weather state.
- Grid state.
- Stale state.
- Fallback state.
- Decision-inhibited state.

The date bar shows:

- Source observation time.
- Source availability time.
- Forecast issue time.
- Source age.
- Stale state.
- Model version.
- Advisory-only status.

The Grid Operations and Risk workspaces also show source and TRA evidence.

Stale thresholds come from backend configuration.

They require operational approval.

## 12. Quality Indicators

The dashboard can show:

- Overall quality.
- Weather quality.
- Grid quality.
- Calibration status.
- Missing fields.
- Provider source.
- Forecast validation status.
- Model status.
- TRA quality.
- Weather source count.

Colors do not replace text labels.

Production quality terms require an approved OSI mapping.

## 13. Time and Data Modes

The frontend distinguishes:

- Historical replay.
- Simulated-present replay.
- Observed data.
- Previous-hour prediction.
- Future forecast.
- Live weather test.
- Experimental imported snapshot.

`DayNavigationBar.tsx` selects available replay dates.

`ReplayControlBar.tsx` changes the simulated cursor.

`ReplayLoadChart.tsx` marks the present-to-forecast boundary.

`frontend/src/context/DashboardTimeContext.tsx` was removed. It exported a
provider and hook that no component imported, and `main.tsx` never mounted it.

The `DashboardTimeContext` name still appears in `frontend/src/types/dashboard.ts`.
That is the API response type for the snapshot `time_context` section and is
unrelated to the removed provider.

`main.tsx` mounts `ErrorBoundary` around the dashboard so a render fault shows
a stale-data warning instead of an empty page.

The active dashboard uses API time context and local state in `Dashboard.tsx`.

## 14. Forecast Displays

The main replay chart can show:

- Forecast uncertainty.
- Forward forecast demand.
- Previous-hour forecast.
- Historical hourly average.
- Revealed actual demand.
- Generation or TRA.
- Corrected System Spin.
- Observed temperature.
- Forecast temperature.

The chart:

- Uses `null` for unavailable points.
- Does not connect unknown gaps.
- Marks the present boundary.
- Provides series controls.
- Provides detailed tooltips.
- Uses a second axis for temperature.

The direct model forecast is +1 hour through +6 hours.

Compatibility values such as 30-minute demand must retain their method label.

## 15. Risk Displays

The Risk workspace shows:

- Generation-need gauge.
- Current-TRA risk timeline.
- Hypothetical post-plan timeline.
- Forecast uncertainty.
- Required reserve.
- Risk drivers.
- TRA freshness.
- Before-and-after plan evidence.

The probability is advisory.

Policy values remain unconfirmed.

The interface must not present a hypothetical plan as an executed action.

## 16. Guidance Interactions

The Guidance workspace lets the user:

- Review the machine-generated suggestion.
- Increase or decrease an aggregate block count.
- Evaluate a stateless what-if plan.
- Restore the system suggestion.
- Review start-by and expected-online times.
- Review interim exposure.

These interactions do not:

- Write to SCADA.
- Start equipment.
- Stop equipment.
- Persist an operator acknowledgement.
- Persist an operator override.

## 17. Live SCADA Test

The experiment accepts:

- `.xlsx`.
- `.csv`.
- `.zip`.

The user can:

- Select latest-as-live mode.
- Select holdout replay.
- Select 3, 6, or 12 holdout hours.
- Include time-aligned weighted weather.
- Run a configured source.
- Upload a source.

The interface labels the session:

- Experimental.
- Read only.
- Isolated from training.
- Isolated from the June replay database.

The backend performs the validation.

Client file acceptance is not a security control.

## 18. Map Layers

### 18.1 Base layers

- NASA Blue Marble is the default base.
- OpenStreetMap is optional.

### 18.2 Weather layers

- Current GOES-East infrared cloud imagery.
- Current NASA Global Precipitation Measurement rainfall coverage.
- Live wind direction.
- Live wind flow.
- Live weighted weather sampling network.

### 18.3 Operational layers

- Generation stations.
- Substations.
- Transmission lines.
- Load centers.
- Operations center.

These infrastructure layers use frontend mock coordinates.

They are not live utility assets.

### 18.4 Storm layer

The Hurricane / Tropical Storm Tracking layer uses the backend National
Hurricane Center service.

It can show active tracks when the source supplies valid positions.

### 18.5 Map failure behavior

Overlay failure must not remove the base map.

The map and dashboard data can refresh on different schedules.

The map also makes browser-side weather calls for wind and sample display.

## 19. Accessibility

Implemented accessibility support includes:

- Native buttons, inputs, selects, and tables.
- Labels for replay controls.
- `aria-label` text for icon-only actions.
- Disabled states.
- Text status in addition to color.
- A chart image role.
- Keyboard-accessible native controls.

Current gaps include:

- No automated accessibility suite.
- No documented keyboard-only acceptance test.
- No screen-reader acceptance record.
- No color-contrast audit.
- No focus-order audit.
- Leaflet controls need an operational accessibility review.
- Animated motion has no documented reduced-motion behavior.

Complete these reviews before production acceptance.

## 20. Responsive Behavior

The desktop shell uses:

```text
minmax(260px, 24vw) minmax(0, 1fr)
```

At wide screens, the map width uses:

```text
clamp(280px, 23vw, 360px)
```

The right workspace always uses the remaining width.

All workspace roots use:

- `width: 100%`.
- `min-width: 0`.
- `min-height: 0`.

At widths below 1280 pixels:

- The body can scroll vertically.
- The map uses a 28-rem height.
- Workspace pages use an automatic height.

At desktop widths:

- The body remains viewport-bound.
- Internal panels can scroll.

Required visual checks:

- 1366 by 768.
- 1920 by 1080.
- A narrow tablet width.
- Browser zoom at 90, 100, and 110 percent.

No automated visual regression suite exists.

## 21. Control-Room Use

The operator should verify:

1. Mode.
2. Date and operational time.
3. Source.
4. Freshness.
5. Quality.
6. Forecast issue time.
7. Model version.
8. Risk policy status.
9. Advisory-only label.

The operator must use approved operating procedures outside WGDSS.

## 22. Theme and Motion

The interface supports dark and light themes.

The browser stores the selected theme in local storage.

Cards use a short entry animation and hover movement.

The map keeps its geographic colors in both themes.

Motion behavior requires an accessibility review.

## 23. Frontend Tests

Run:

```powershell
cd frontend
npm test
npm run build
```

Current tests cover:

- Dashboard rendering.
- Tab navigation.
- Replay play and step.
- Replay date seeking.
- Demand charts.
- Replay chart series and tooltip behavior.
- Scenario comparison.
- Live SCADA upload settings.

Current gaps include:

- End-to-end browser tests.
- Accessibility automation.
- Dedicated map tests.
- Visual regression tests.
- Network failover tests.
- 1366 by 768 screenshot tests.

## 24. Security Rules

- Do not put a secret in frontend source.
- Do not put a secret in `VITE_*`.
- Do not trust client-side authorization.
- Do not expose backend file paths.
- Validate uploads in the backend.
- Add authentication before production.
- Add an approved Content Security Policy.
- Keep the browser outside the OT network.

## 25. Build

Run:

```powershell
cd frontend
npm ci
npm test
npm run build
```

`npm run build` performs:

1. TypeScript validation with `tsc --noEmit`.
2. A Vite production build.

Output:

```text
frontend/dist
```

The repository does not contain a production static web-server configuration.

## 26. Required Confirmations

Confirm:

1. Supported control-room resolutions.
2. Browser and kiosk policy.
3. Accessibility acceptance criteria.
4. Theme policy.
5. Alarm colors and terms.
6. Data freshness thresholds.
7. Quality labels.
8. Operator acknowledgement workflow.
9. Operator override workflow.
10. Map data licensing and production terms.
11. Weather and storm service levels.
12. Production authentication and roles.
13. Session and inactivity behavior.
14. Frontend owner and support contact.
