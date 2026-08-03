# Frozen Model and Intermittent Data Audit

## Audit Scope

This audit verifies the eight phases in
`docs/FROZEN_MODEL_LIVE_DATA_IMPLEMENTATION_PLAN.md` against the code, tests,
and a real October-May artifact export.

Audit date: 2026-07-26

Branch: `experiment/live-scada-snapshot`

WGDSS remains read-only decision support. `BATCH_SCADA_EXPORT` means periodic
file ingestion, not a continuous or approved T&TEC historian connection.

## Current Artifact Follow-up

The artifact values in the original audit below are historical evidence for
the schema-v2 export reviewed on 2026-07-26. They are not the current deployment
pin.

On 2026-08-03, the corrected feature pipeline produced a schema-v3 artifact.
Schema v3 can preserve a reproducible baseline-active horizon. The current
artifact uses fitted models at +1h and +2h and
`seasonal_naive_weekly` at +3h through +6h. Its reviewed SHA-256 is
`52c5c7363837a9d4d6c030c71319650a3480c448f9e29bf2c062e5873507bacf`.
Its state is `TECHNICALLY_VALIDATED_PROTOTYPE`, not operationally approved.
See [MODEL_ARTIFACT_STATUS.md](MODEL_ARTIFACT_STATUS.md).

## Phase Evidence

| Phase | Implementation evidence | Test evidence | Status |
|---|---|---|---|
| 1. Frozen model artifact | `app/services/frozen_model_artifact_service.py`, `app/services/frozen_snapshot_model_service.py`, `scripts/export_frozen_demand_model.py` | `tests/test_frozen_model_artifact_service.py`, `tests/test_frozen_snapshot_model_service.py` | Complete |
| 2. Unified as-of features | `app/services/as_of_forecast_feature_service.py` | `tests/test_as_of_forecast_feature_service.py` | Complete |
| 3. Repeatable import provider | Existing raw importer/alignment services plus `app/providers/batch_scada_grid_provider.py` | Import/alignment suites and `tests/test_batch_scada_grid_provider.py` | Complete |
| 4. Batch worker | `app/services/scada_batch_ingestion_service.py`, `scripts/run_scada_batch.py` | `tests/test_scada_batch_ingestion_service.py` | Complete |
| 5. Forecast orchestrator | `app/services/operational_forecast_orchestrator.py` | `tests/test_operational_forecast_orchestrator.py` | Complete |
| 6. Frozen June replay | `app/services/scada_replay_forecast_service.py`, `app/services/demo_replay_service.py` | `tests/test_scada_replay_forecast_service.py`, `tests/test_demo_replay_service.py` | Complete |
| 7. API/dashboard provenance | `app/services/dashboard_service.py`, `app/services/model_status_service.py`, `app/schemas/dashboard.py`, `frontend/src/components/DayNavigationBar.tsx` | Dashboard/model-status tests and frontend tests/build | Complete |
| 8. Historian boundary | `app/providers/historian_grid_provider.py`, provider factory and configuration | `tests/test_historian_grid_provider.py` | Complete as a disabled boundary |

## Correctness Findings

The audit identified and corrected these material gaps:

- Artifact release now selects one newest released result per horizon and
  requires a complete 1h-through-6h set.
- The artifact records the exact ordered 146-element model vector, fitted
  transforms, calibration, chronological selection evidence, training-source
  hashes, and the selected baseline gate.
- An optional expected SHA-256 is checked before `joblib` deserialization.
- As-of fingerprints include the complete model input rather than a small
  subset, and replay/batch feature rows are proven identical for identical
  source state.
- June replay cannot fit or silently substitute a dynamic direct-horizon
  model. Missing or invalid frozen artifacts fail closed.
- A direct forecast cohort is accepted only when all six horizons share the
  exact source boundary, issue time, artifact, and feature fingerprint.
- Batch deduplication is content-hash based, so renamed copies do not create
  duplicate imports or forecasts.
- Observation, source availability, aligned issue time, and target time remain
  distinct. A completed interval is not issued before its aligned issue time.
- Failed forecast attempts remain retryable; the successful-forecast watermark
  advances only after a complete issue succeeds.
- A newer batch grid snapshot cannot be paired with an older frozen forecast.
- Batch dashboard mode cannot be shadowed by automatic mock replay creation.
- Current TRA is held constant across no-action horizons and is never inferred
  from future observations.
- The historian provider remains transport-free and exposes no control, write,
  acknowledgment, start, or stop method.

## Artifact Reproduction

The audited local export was generated with:

```powershell
cd backend
venv\Scripts\python.exe scripts\export_frozen_demand_model.py `
  --output var\models\wgdss-demand-v5.joblib
```

Audit export:

- Schema: `wgdss-frozen-demand-model-v2`
- Model version: `demand-forecast-v5.0`
- Training range: 2025-10-01 through 2026-05-31
- Training rows: 23,217
- Direct horizons: 1, 2, 3, 4, 5, and 6 hours
- Ordered model-vector fields: 146
- SHA-256:
  `af699cd148ac0f9c3f682c2d2e8ebf83c42525279fe40cbc9d660906e3bc23eb`

The `.joblib` is intentionally ignored by Git. A reviewed deployment must
provide the artifact and pin the reviewed hash in
`FROZEN_DEMAND_MODEL_ARTIFACT_SHA256`.

## Replay and Batch Equivalence

At issue time `2026-06-23 22:00`:

- frozen metadata status: `READY`;
- as-of diagnostics: `READY_WITH_WARNINGS`;
- all six direct horizons were present;
- replay and batch feature fingerprint:
  `7fb0792cb73890233011778020f15db3541a9c2a3a787a847684183bb7e41ce0`;
- replay and batch predictions were identical:
  `1128.73, 1069.14, 1033.51, 1005.87, 1003.85, 1008.14 MW`;
- artifact size and modification time did not change during inference.

This proves deterministic frozen inference for identical available source
state. It is not a claim of production forecast accuracy.

## Validation Results

- Backend: 207 tests passed.
- Alembic: no new upgrade operations detected.
- Frontend Vitest: 12 tests passed.
- Frontend production build: passed.
- Python compile and whitespace validation: passed.
- FastAPI startup preloaded the audited artifact as `READY`; a real
  `/api/dashboard/snapshot` request returned HTTP 200 with all six direct
  horizons. Archived weather also exercised its safe fallback path when one
  external request was temporarily unavailable.

## Production Gates

The implementation is complete as a prototype boundary. Production use still
requires:

- an approved, signed model release and configured artifact hash;
- official T&TEC/OSI tag definitions, units, and quality meanings;
- an approved periodic-export or read-only historian transport;
- approved OT/IT network, identity, TLS, certificate, and secrets controls;
- PostgreSQL-backed shared job state, monitoring, alerting, backup, and
  retention policy;
- engineering approval of reserve targets, generation blocks, lead times, and
  operator workflow;
- broader seasonal/outage validation and operator acceptance testing.

No endpoint, credential, unit, threshold, or SCADA control capability is
invented by this implementation.
