# Frozen Demand Model Artifact Status

Last reviewed: 2026-08-03

## Decision

The current frozen demand model artifact has this approval state:

`TECHNICALLY_VALIDATED_PROTOTYPE`

This state means that the artifact passed repository-level integrity, schema,
training-boundary, target-blindness, and historical replay checks. It can be
used for WGDSS demonstration, replay, and engineering evaluation.

This state does **not** mean operational approval. T&TEC engineering has not
approved the model for production forecasting or generation decisions. The
repository does not contain a formal model registry or approval workflow.

## Reviewed Artifact

| Field | Reviewed value |
| --- | --- |
| Path | `backend/var/models/wgdss-demand-v5.joblib` |
| SHA-256 | `52c5c7363837a9d4d6c030c71319650a3480c448f9e29bf2c062e5873507bacf` |
| Schema | `wgdss-frozen-demand-model-v3` |
| Model version | `demand-forecast-v5.0` |
| Feature profile | `demand_weather_grid_state_v5` |
| Created | `2026-08-03T15:17:06.524662+00:00` |
| Training period | 2025-10-01 02:00 through 2026-05-31 23:00 |
| Training rows | 23,217 |
| Snapshot used for training | `false` |

The artifact is a hybrid direct-horizon package. The +1h and +2h horizons use
validated fitted models. The +3h through +6h horizons use the stronger
reproducible same-hour-last-week baseline. The schema-v3 package records that
choice instead of presenting a weaker machine-learning candidate as active.

| Horizon | Active method | Holdout MAE | Holdout RMSE | Holdout MAPE |
| --- | --- | ---: | ---: | ---: |
| +1h | Ridge + SimilarPeriods | 18.5170 MW | 23.7991 MW | 1.6015% |
| +2h | LoadStateResidualHistGradientBoosting + SimilarPeriods | 21.4333 MW | 27.7050 MW | 1.8593% |
| +3h | seasonal_naive_weekly | 26.1385 MW | 37.3011 MW | 2.3141% |
| +4h | seasonal_naive_weekly | 25.8834 MW | 37.3951 MW | 2.2893% |
| +5h | seasonal_naive_weekly | 26.1881 MW | 37.4770 MW | 2.3138% |
| +6h | seasonal_naive_weekly | 25.6346 MW | 37.0667 MW | 2.2656% |

These are prototype chronological holdout measurements. They are not a
production service-level guarantee.

The cutoff-safe June audit used 181 issue times at three-hour intervals. It
scored each target only after the target occurred. This is stronger evidence of
unseen-period behavior than the selection metrics above, but it is still one
short month of historical replay.

| Horizon | June MAE | June RMSE | Persistence MAE | Same-hour-yesterday MAE |
| --- | ---: | ---: | ---: | ---: |
| +1h | 17.49 MW | 25.22 MW | 79.52 MW | 52.45 MW |
| +2h | 22.50 MW | 31.24 MW | 102.67 MW | 49.34 MW |
| +3h | 42.34 MW | 59.21 MW | 113.70 MW | 51.30 MW |
| +4h | 42.35 MW | 58.95 MW | 122.30 MW | 52.34 MW |
| +5h | 42.46 MW | 58.26 MW | 135.62 MW | 49.41 MW |
| +6h | 42.37 MW | 59.23 MW | 150.60 MW | 51.39 MW |

The higher +3h through +6h June errors are an explicit limitation. They are one
reason the artifact is not operationally approved.

## Integrity Controls

The reviewed deployment pin is:

```dotenv
FROZEN_DEMAND_MODEL_ARTIFACT_SHA256=52c5c7363837a9d4d6c030c71319650a3480c448f9e29bf2c062e5873507bacf
```

`FrozenSnapshotModelService` calculates the file hash before deserialization.
It fails closed when the configured hash does not match. Runtime forecast rows
use `TECHNICALLY_VALIDATED_PROTOTYPE` only when the artifact is ready and the
configured pin matches. An unpinned ready artifact uses
`UNPINNED_PROTOTYPE`.

The artifact file is ignored by Git. Each deployment must receive the reviewed
artifact through an approved transfer path. The receiving team must calculate
the SHA-256 again before startup.

## Review Evidence

- The artifact manifest matches the current feature order and vector length.
- The training end is before June 2026.
- The artifact states that the imported snapshot did not enter training.
- Frozen inference does not fit or refit preprocessing.
- The integrity audit passed against cutoff-safe June replay rows.
- Changing an inference target does not change its prediction.
- One +1h prediction was within 0.01 MW of its target by coincidence. The
  target-mutation check confirmed that changing target values did not change
  any prediction.
- Backend tests cover hash mismatch, corrupt artifacts, schema mismatch,
  repeatability, target blindness, baseline-active horizons, and approval labels.

## Approval Limits

The following items remain open:

1. T&TEC must confirm SCADA tag meanings, units, quality policy, and data use.
2. T&TEC must approve forecast acceptance limits and prediction-interval targets.
3. The project needs at least twelve months of representative approved history.
4. The project needs a permanently untouched final test period.
5. The project needs formal model, application, security, and operations approval.
6. The project needs an approved model registry or controlled artifact store.
7. Production PostgreSQL, OSI integration, monitoring, and rollback remain unproven.

Until those items close, WGDSS remains read-only advisory decision support.
