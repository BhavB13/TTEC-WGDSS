# Current Status

Last updated: 2026-08-04

## Final Audit Candidate

The working tree after `cd2ef88` contains the final cleanup and handoff audit.
It is not tagged or approved yet. The audit removes confirmed dead artifacts,
pins the tested direct dependencies, adds lint and dependency-security gates,
fixes two replay defects, and rewrites the root setup guide.

Use [docs/FinalAuditAndHandoffReport.md](docs/FinalAuditAndHandoffReport.md) for
the exact cleanup, validation evidence, remaining limitations, and required
external approvals. Keep `v1.0-handover-rc1` unchanged as the pre-audit
release-candidate reference.

## Release State

Tag `v1.0-handover-rc1`, branch `main`. Code-freeze commit `bf488dc`; resolve
the tagged commit with `git rev-list -n 1 v1.0-handover-rc1`.

This is a **release candidate for technical handover of an unfinished
program**. It is not an operational release.

Validation evidence for this tag:
[docs/ReleaseRecord-v1.0-handover-rc1.md](docs/ReleaseRecord-v1.0-handover-rc1.md).

What is not built, and who must build it:
[docs/NotImplementedRegister.md](docs/NotImplementedRegister.md).

## Frozen Forecast Artifact

The corrected October-May dataset was retrained on 2026-08-03. Schema v3 now
preserves a reproducible baseline when that baseline beats every fitted model
for a horizon. The current artifact therefore uses fitted models at +1h and
+2h, and the same-hour-last-week baseline at +3h through +6h.

The reviewed artifact SHA-256 is
`52c5c7363837a9d4d6c030c71319650a3480c448f9e29bf2c062e5873507bacf`.
The local backend configuration pins this exact hash. The integrity audit
passes the October-May cutoff, manifest, target-blindness, and June replay
checks.

The approval state is `TECHNICALLY_VALIDATED_PROTOTYPE`. It is not operational
approval and it is not T&TEC engineering approval. See
[docs/MODEL_ARTIFACT_STATUS.md](docs/MODEL_ARTIFACT_STATUS.md) for the artifact
manifest, metrics, evidence, and remaining approval gates.

## Snapshot

WGDSS is operational as a weather/grid control-room demonstration with an
immutable synthetic archive plus an optional historical June SCADA overlay.

The dashboard currently uses `MockGridProvider`. It is explicitly labelled
`SIMULATED` and is suitable for demonstration, training, replay, and UI
validation only. It is not live T&TEC dispatch telemetry.

With `DEMO_REPLAY_ENABLED=true` (the local demonstration default), the dashboard
consumes a persistent June replay. When the five-tag historical archive has been
imported, the current June hour is sourced from that archive and labelled
`HistoricalScadaReplay`; otherwise it uses the deterministic synthetic
archive. Neither path is a live T&TEC feed.

## Implemented And Validated

- Provider-based live weather and forecast data with quality metadata.
- Historical SCADA replay weather uses cutoff-safe archived ECMWF IFS, NOAA
  GFS, and DWD ICON runs when available, with a past-only fallback.
- Dashboard snapshot API, map overlays, wind display, scenario profiles, and
  historical analytics.
- SCADA CSV import with raw-source preservation, header normalization, timestamp
  parsing, interval/provenance metadata, stable record hashes, raw and
  normalized quality, anomaly reports, duplicate-file protection, and
  cross-file record deduplication.
- Historical replay keeps demand, TRA generation, TA available capacity, and
  corrected System Spin as separate quantities. The dashboard displays the
  corrected spin tag in MW and retains TRA-minus-demand only as a diagnostic.
- Revealed demand and TRA chart lines now share the same observation-hour
  source timeline. Forecast/risk history remains a separate availability-gated
  copy, preventing synthetic fallback values from contaminating the TRA display
  or post-event actuals from leaking into model inputs.
- Raw irregular SCADA intervals are preserved unchanged. Derived civil-hour
  snapshots use duration-weighted interval overlap, never row number, nearest
  row, or exact-hour lookup.
- Source-to-snapshot reconciliation recomputes hourly demand from raw intervals,
  records duplicate removal, compares candidate alignment methods on an
  untouched chronological holdout, and flags numerical mismatches above 0.1 MW.
- Observation hour, exact source availability, and model issue time are handled
  as separate timestamps. Replay charts show post-event values at their actual
  observation hour; forecast features are unavailable until every contributing
  interval has finalized.
- Snapshot availability comes from the latest contributing source interval end;
  forecast issue times are rounded forward only after that exact availability,
  preventing future interval aggregates from leaking into model features.
- Leakage-safe direct 1h through 6h forecast rows with demand lags, rolling
  trends, SCADA temperature, observed weather, and issued-or-past-only weather
  outlook features.
- Target-hour historical features are now distinct from issue-hour load-state
  features. Same-hour-yesterday, same-hour-weekly, and seven-day target-hour
  averages are keyed to `target_timestamp` and are included only when their
  source interval was available by forecast issue time.
- The current derived dataset contains 23,217 direct-horizon rows from 5,832
  hourly SCADA snapshots spanning October 2025 through June 2026, rebuilt on
  2026-08-03 under the corrected availability gating. This remains historical
  replay/calibration data, not a live SCADA stream.
- Per-horizon comparison of persistence/time-series baselines, Ridge,
  `HistGradientBoostingRegressor`, `RandomForestRegressor`, and
  `ExtraTreesRegressor` using nested
  expanding-window validation and an untouched chronological holdout.
- Leakage-safe similar-period matching compares target hour, forecast
  temperature, day type, season, humidity, rainfall, cloud, current demand, and
  recent trend. Pure similarity and ML/similarity blends compete with every
  other candidate per horizon.
- Trinidad calendar features separate weekdays, weekends, fixed/movable public
  holidays, configurable variable holidays, and wet/dry seasons.
- Forecast responses include 80% prototype prediction bounds, horizon MAE/RMSE/MAPE,
  peak-demand error, adjusted temperature/load correlation, comparable
  historical examples, and major contributing factors. Bounds use residuals
  from cutoff-safe expanding-window calibration and report holdout coverage.
- Temperature balance points and hour/season normals are learned inside each
  training cutoff. Nonlinear cooling/heating degrees, humidity interaction,
  temperature deviation/rate, permutation importance, and a no-temperature
  ablation are retained as model evidence; no fixed MW-per-degree adjustment is
  active in the replay forecaster.
- Model inputs are median-filled and clipped to training-only 0.5/99.5
  percentile bounds. Missing/outlier diagnostics are stored per forecast, and
  an isolated abnormal current-demand reading is constrained by validated
  similar-period spread and holdout RMSE.
- Exact-cursor replay forecast artifacts with calibrated uncertainty, model
  version, candidate metrics, feature profile, and prototype/validated status.
- SCADA replay preflight gate requiring all five tags, Good-quality samples, and
  at least eight aligned hours before imports or training mutate the database.
- Supervised refresh command requiring 48 Good-quality snapshots by default and
  newer data before model retraining.
- Alembic migration chain checked cleanly, including legacy repair of
  `scada_grid_snapshots.missing_fields`.
- Deterministic 8,760-row 2025 SCADA/weather demonstration archive.
- June replay cursor with Play/Pause/Step/Reset, configurable interval/rate, and
  persistent progress.
- Replay bounds now come from quality-accepted five-tag SCADA evidence rather
  than the nominal calendar month. The current archive supports June 3 through
  June 26; only complete days are selectable for as-of model testing. June 11,
  16, and 21 remain visible as source-quality gaps but are excluded from the
  live-like date selector, while June 27-30 are excluded because TA/TRA is not
  available.
- Selecting a replay date now seeks the persisted cursor to midnight and runs
  the same frozen demand, capacity-risk, guidance, and forward-chart path used
  by the latest simulated-live interval. It no longer switches to a static
  completed-day-only view. Manual seek persists across refreshes; `Sync Now`
  explicitly returns to the latest usable SCADA interval.
- Model training cutoff and forecast issue time are separate provenance fields.
  The frozen `demand-forecast-v5.0` status reports its May 31 training cutoff,
  while each replay forecast reports the selected June as-of issue time.
- The load chart now compares each revealed hour with the frozen model's
  previous-hour `+1h` forecast. Stored issued cohorts are preferred; missing
  cohorts are reconstructed from the exact `t-1` cutoff, labelled as such, and
  summarized with elapsed `+1h` MAE. The current-cursor full-day profile is not
  used as the past accuracy trace.
- Full-day weather-informed load forecast, revealed actuals, historical hourly
  baseline, 48-hour trends, and 12-month analytics. Persisted 1h-through-6h artifacts
  replace the corresponding chart points only when their source cursor matches
  exactly; mismatched or future artifacts are ignored.
- The replay full-day model now includes exact 1/2/3/6/24/48/168-hour demand lags,
  trailing 3/6/12/24-hour means, short load ramps, and the residual between the
  recent load state and the historical hourly profile. Its level correction is
  the median of six recent profile residuals, which follows sustained movement
  without allowing one bad interval to dominate. A regularized
  load-state/weather residual model and blend tune on a middle chronological
  partition and activate only when they beat the preselected statistical method
  on a separate newest holdout; otherwise the moving profile remains active.
  Ridge inputs and residual corrections are clipped to
  robust ranges learned from the training partition. Current Spin, TA, TRA, and
  weather are model context; future chart points recurse on prior predictions
  and never read unrevealed source demand.
- Forecast training is source-regime strict. A SCADA-backed day uses only
  finalized SCADA intervals and keeps model issue time separate from the later
  chart reveal time. A day outside complete SCADA coverage uses the synthetic
  archive, synthetic weather context, and `simulation` label; SCADA rows are
  never silently mixed with synthetic fallback values.
- Three-source, per-field hourly weather consensus with timestamp synchronization
  and explicit degradation when any source is unavailable.
- Current-clock June alignment with real-time automatic playback and manual
  accelerated controls.
- Continuous capacity-risk probability for every valid horizon through six
  hours. The engine calculates `projected reserve = forecast TRA - forecast
  demand` and evaluates the probability that actual reserve falls below the
  configurable 30 MW project target using calibrated forecast residuals. The
  API exposes the selected horizon's demand, TRA, projected reserve, target,
  surplus/deficit, uncertainty provenance, status, and earliest expected
  insufficiency. Corrected System Spin remains separate SCADA context. Reserve
  policy, status bands, unit blocks, and lead times are configurable and returned
  as `PROTOTYPE_UNCONFIRMED`; they are not approved utility settings.
- Current-TRA anchored aggregate capacity planning. The no-action profile holds
  the exact TRA displayed in the dashboard at every horizon. A separately
  labelled hypothetical profile can add up to three configurable small blocks
  only after the 20-minute lead time. The current 15 MW value remains
  `UNCONFIRMED`; heavy-set MW guidance is disabled until approved capacities
  are configured. Baseline risk never changes because of a proposed action.
- The dashboard snapshot now includes current TRA evidence, before/after risk,
  aggregate block definitions, proposed starts, deadlines, interim exposure,
  warnings, and a machine-generated suggestion with an auditable mathematical
  basis. The suggestion remains fixed while an operator compares a different
  what-if plan. A bounded 15-minute endpoint recalculates a plan without
  persisting instructions or communicating with SCADA. Guidance permanently
  states that manual operator action is required, and shutdown advice remains
  excluded.
- Synthetic replay no longer defines corrected Spin as `TRA - demand`; it uses
  a separately generated, explicitly simulated series. Historical replay still
  reads the exported corrected-spin tag directly.
- Repository audit found no XGBoost dependency or XGBoost implementation. The
  existing tested Ridge, histogram gradient boosting, random forest,
  extra-trees, baseline, similarity, and blend candidates were preserved.
- Registry-based historical imports with schema mapping, validation, SHA-256
  deduplication, and documented recalibration/retraining steps.
- Frozen October-May direct-horizon release artifact with exact ordered feature
  schema, fitted transforms, chronological baseline gate, source hashes,
  uncertainty calibration, optional pre-deserialization SHA-256 pinning, and
  no runtime fit/refit path.
- Shared as-of feature construction now produces identical feature
  fingerprints and direct forecasts for replay and intermittent batch modes
  when their source boundary is identical.
- Intermittent file ingestion is exposed through
  `BatchScadaGridProvider`. It uses content-hash deduplication, separate
  complete-data and successful-forecast watermarks, aligned issue boundaries,
  failed-issue retry, and complete 1h-through-6h frozen cohorts. It is labelled
  `BATCH_SCADA_EXPORT`, never live SCADA.
- A newer batch grid boundary cannot be combined with a stale frozen forecast
  cohort; missing or invalid frozen inference fails closed rather than invoking
  runtime training or substituting the statistical full-day profile.
- The full-day chart now draws the cyan forecast only from the latest observed
  boundary forward. Retrospective profile values are no longer overlaid on
  already observed demand, and the displayed MAE is explicitly labelled as
  validation evidence.
- A read-only frozen-model integrity audit verifies the October-May cutoff,
  compares June predictions with honest baselines, checks for exact target
  copying, and confirms that changing the inference target does not alter a
  prediction.
- The future historian provider remains configuration-disabled and
  transport-free. It has no write, control, acknowledgment, start, or stop
  capability.

## Current Data Limitation

The supplied June archive contains the five required historical SCADA exports:
Demand, Temperature, Spin, TA, and TRA. It supports prototype training, replay,
and validation only. Demand and Spin are labelled `Other`, so 569 aligned hours
are conditionally usable rather than `Good`; 153 other hourly buckets are
degraded by coverage or excluded quality. Less than one month of common history
is insufficient for seasonal, holiday, outage, or production validation.
Full five-tag replay evidence ends on June 26; demand, temperature, and spin
rows after that date must not be presented as complete capacity evidence.

Open-Meteo historical weather supplies observed humidity, rainfall, cloud,
wind, and pressure at Piarco. Because archived provider-issued forecast runs
were not supplied, missing target-hour forecasts use an explicitly labelled
past-observation hourly baseline. Future observed weather is never used as a
forecast feature.

## Latest Validation

The current frozen artifact metrics are recorded in
[docs/MODEL_ARTIFACT_STATUS.md](docs/MODEL_ARTIFACT_STATUS.md). Older results
below are retained only when they describe a separate replay method or a prior
defect investigation. They must not replace the reviewed artifact metrics.

- The June 20 02:00 demand source interval is 1,028.35 MW. Because the following
  interval begins at 02:59:10, the correct duration-weighted 02:00-03:00 value is
  1,027.966 MW. The prior 745 MW dashboard value was a synthetic fallback caused
  by keying replay rows to rounded availability time; the corrected replay keys
  them to observation hour and keeps availability only for as-of gating.
- On the supplied June demand export, interval-overlap hourly alignment produced
  lower mean 1h-through-6h chronological baseline error (42.812 MW MAE,
  53.464 MW RMSE) than containing-interval midpoint (46.520/58.217 MW)
  and nearest-interval midpoint (46.447/58.190 MW) methods.

- The real June ZIP pipeline imports filename-independent CSV members and
  creates 722 hourly buckets. The active combined historical store currently
  contains 26,478 leakage-gated direct 1h-through-6h training rows; June data
  remains historical replay/calibration input rather than a live feed.
- A provenance audit of the five-member archive reads 2,750 unique interval
  rows, 1,631 `good`, 6 `uncertain`, and 1,113 `unknown` normalized quality
  values. With an explicit June reporting boundary it flags one spillover
  interval, two out-of-interval minima, and two out-of-interval maxima without
  deleting or silently repairing them.
- The schema-v3 frozen artifact uses fitted models at +1h and +2h and the
  stronger `seasonal_naive_weekly` baseline at +3h through +6h. Its untouched
  chronological holdout MAE is 18.52, 21.43, 26.14, 25.88, 26.19, and 25.63 MW.
  These remain prototype results, not production guarantees.
- For the full-day replay selector, rolling chronological holdout MAE at the
  June 15, June 20, and June 25 10:00 checkpoints is 11.67, 8.37, and 10.31 MW,
  compared with 37.04, 28.26, and 31.49 MW for the hourly-average baseline.
  These are one-month replay results, not seasonal or production validation.
- The June 30 screenshot exposed a source-regime mismatch: a 569-row SCADA
  model was being compared with a synthetic day outside complete SCADA
  coverage. Source routing reduced chart MAE against revealed values from
  187.15 MW to 8.91 MW and maximum absolute error from 353.85 MW to 71.11 MW.
- A read-only June audit rebuilt as-of features at 181 issue times and scored
  1,086 frozen +1h-through-6h predictions only after their targets occurred.
  It confirmed target-value blindness. MAE was 17.49, 22.50, 42.34, 42.35,
  42.46, and 42.37 MW for +1h through +6h. One +1h result was within 0.01 MW of
  the target by coincidence; changing the target did not change the prediction.
- Source-code review of 2026-07-29 fixed eighteen defects, referred three to the
  risk register, and withdrew one applied change after independent review. A
  second independent pass found `CR-021`, a high-severity availability-leakage
  defect in the isolated live-SCADA experiment feature builder of the same class
  as `CR-001`. Experiment results produced before that fix were not
  leakage-safe and must not be compared with later results. The test counts
  below are the post-review figures. The review record is
  [docs/CodeReviewFindingsAndFixes.md](docs/CodeReviewFindingsAndFixes.md).
- Release candidate `v1.0-handover-rc1` validation on 2026-08-03: 247 backend
  tests pass, 13 frontend tests pass, the production build passes, a clean
  database upgrades through 22 migrations to head `4e1f2a3b5c84` and reports no
  drift, the frozen artifact hash matches its pin, and a live Uvicorn
  `/api/v1/dashboard/snapshot` returns HTTP 200 with all six direct horizons
  and correct advisory labels. Two defects were found and fixed during that
  validation: the dashboard snapshot returned HTTP 500 for the first 48 hours of
  the replay window because a mixed SCADA/synthetic training history starved the
  full-day forecast, and the Station Dispatch list was clipped at the 1366x768
  control-room width. Both are recorded in
  [docs/ReleaseRecord-v1.0-handover-rc1.md](docs/ReleaseRecord-v1.0-handover-rc1.md)
  section 5.
- Backend suite: 246 tests pass at the previous record, 247 at
  `v1.0-handover-rc1`, including ingestion, resampling, leakage,
  forecasting, replay, dashboard, continuous operating risk, exact 20/50/80%
  probabilities, chronological Brier-score backtesting, current-TRA anchoring,
  20/60-minute lead-time behavior, unavailable telemetry, block limits, and the
  capacity-plan API, frozen artifact integrity, deterministic as-of features,
  batch content deduplication/watermarks, complete frozen cohorts, the
  fail-closed historian boundary, feature-availability gating, and response
  header behaviour.
- Frontend Vitest suite: 13 tests pass.
- Frontend production build passes.
- The Risk and Guidance workspaces were visually verified at 1366x768 with no
  document scroll, horizontal overflow, overlapping panels, or clipped risk
  bands. Guidance uses internal scrolling only for longer operator-check lists.
- Both the current database and a clean database upgraded from revision zero
  pass `alembic check`.
- A real Uvicorn request to `/api/dashboard/snapshot` returns all direct
  1h-through-6h exact-cursor horizons, confidence bounds, alignment evidence,
  metrics, similar examples, and capacity-risk-v5.0 output.
- A runtime snapshot invariant check confirmed that every no-action horizon
  equals the displayed 1,285.16 MW current TRA. Its 22.13% peak no-action risk
  produced a one-block recommendation; a one-block what-if reduced hypothetical
  post-plan peak risk to 16.52% without changing the baseline.

## Next Operational Step

Obtain at least twelve months of engineering-approved exports spanning seasons,
holidays, outages, and dispatch regimes. Review the meaning of `Other` quality
with T&TEC engineering, then rerun chronological validation before considering
any model trusted or any connection to a read-only historian/SCADA interface.
