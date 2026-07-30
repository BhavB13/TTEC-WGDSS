# Next Tasks

## Recommended Order

1. Rebuild the derived forecast dataset and retrain the frozen artifact against
   the corrected feature-availability gating applied on 2026-07-29. The current
   `demand-forecast-v5.0` artifact and every recorded accuracy figure predate
   that correction and are unverified. Re-run per-horizon chronological
   baseline comparison and prediction-interval coverage, then record the
   results as a new release. Do not present the existing figures as validated.
   See `ML-019` and
   [docs/CodeReviewFindingsAndFixes.md](docs/CodeReviewFindingsAndFixes.md).
2. Decide the timezone storage contract before any PostgreSQL deployment.
   Hour bucketing currently assumes SQLite returns stored wall-clock field
   values. See `KR-009`.
3. Obtain at least twelve months of exports for the same five tags, including
   seasonal demand, holidays, outages, maintenance, and dispatch changes.
4. Have SCADA/control engineering define the operational meaning of `Other`,
   `Questionable`, and any future quality codes before changing quality gates.
5. Obtain archived weather forecast runs with genuine issuance timestamps if
   available; until then retain the explicitly degraded past-observation
   weather baseline.
6. Obtain an engineering-approved Trinidad and Tobago holiday/event calendar,
   including Divali, Eid, one-off public holidays, major industrial shutdowns,
   and system events. Supply approved variable dates through
   `FORECAST_EXTRA_HOLIDAY_DATES` until a maintained calendar feed exists.
7. Re-run the ZIP replay pipeline, compare every horizon to chronological
   baselines, inspect residual calibration by horizon/regime, and require an
   engineering model-approval record before promoting `PROTOTYPE` results.
8. Configure an external supervised refresh schedule only after replay data is
   adequate and the active model has been reviewed by engineering.
9. Add a real grid provider only through a controlled historian/API/OPC-UA/CSV
   export integration. Keep `MockGridProvider` available for demo and testing.
10. Obtain an approved aggregate generation roster: small/heavy block MW,
    startable counts, startup/synchronization and ramp times, outages, fuel
    constraints, and operator restrictions. Until then keep the 15 MW small
    value unconfirmed and heavy MW guidance disabled.
11. Obtain shutdown lead time, ramp-down, minimum run/down-time, reserve, and
    verification rules before adding any shutdown guidance.
12. Replace the app-local capacity-plan context cache with a shared expiring
    store before running multiple API workers.
13. Add operational observability before production: structured logs, import and
    refresh job monitoring, alert routing, backup/restore checks, and access
    control.
14. Complete `docs/SCADA_OSI_CONFIRMATION_REGISTER.md` with T&TEC control
    engineering and the OSI system owner before changing tag semantics, units,
    quality gates, reserve policy, start recommendations, or provider settings.
15. Select a production read-only integration pattern and complete the controls
    in `docs/SCADA_OSI_READ_ONLY_SECURITY.md`; do not implement a connector
    until its interface and OT boundary are approved.

## Do Not Do Yet

- Do not label simulated grid data as live SCADA.
- Do not auto-train inside the FastAPI request process.
- Do not activate ML merely because it runs; it must beat chronological
  baselines and be reviewed with enough representative data.
- Do not treat the June historical exports as a live feed or a production model.
- Do not substitute future actual weather, TA, TRA, Spin, or demand for data
  that would have been known at forecast issuance time.
