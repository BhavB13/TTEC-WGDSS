# Risk and Suggestion Logic

## 1. Purpose

WGDSS estimates the probability that running capacity will not meet forecast
demand plus a configured reserve target.

The user interface calls this probability `Generation Need`.

WGDSS then creates an advisory suggestion.

The operator makes the decision.

WGDSS does not execute the decision.

## 2. Operational Separation

Keep these functions separate:

| Function | Purpose | Output | Current status |
| --- | --- | --- | --- |
| Demand forecasting | Estimate future system demand | Demand and uncertainty by horizon | Implemented |
| Capacity-risk calculation | Estimate reserve shortfall probability | Continuous probability and status | Implemented with prototype policy |
| Generation suggestion | Find a feasible aggregate capacity scenario | Advisory block proposal | Implemented with unconfirmed roster |
| Operator decision | Review evidence and approved procedures | Human decision | Outside WGDSS |
| Operational execution | Start, stop, or dispatch equipment | Physical system action | Not implemented and prohibited |

No API route writes to SCADA or generation equipment.

### 2.1 Current code locations

| Function | Repository location |
| --- | --- |
| Continuous capacity risk | `backend/app/services/risk_probability_engine.py` |
| Aggregate capacity plan | `backend/app/services/capacity_planning_service.py` |
| Compatibility recommendation output | `backend/app/services/recommendation_engine.py` |
| Risk and reserve settings | `backend/app/core/config.py` |
| Probability contract | `backend/app/schemas/probability.py` |
| Capacity-plan contract | `backend/app/schemas/capacity_plan.py` |
| Dashboard response contract | `backend/app/schemas/dashboard.py` |
| Dashboard snapshot route | `backend/app/api/dashboard.py` |
| Stateless what-if route | `backend/app/api/capacity_plan.py` |

## 3. Input Roles

### 3.1 Forecast demand

The demand model supplies:

- Forecast demand.
- Forecast uncertainty.
- Forecast horizon.
- Forecast timestamp.
- Confidence interval.
- Model and source evidence.

### 3.2 Total Available

Total Available (TA) is current capacity context.

The current mapping is:

```text
GSYS SYSTEM_AVAIL_TOTAL -> available_capacity_mw
```

Its definition and unit require confirmation.

TA is not immediate running capacity.

### 3.3 Total Running Availability

Total Running Availability (TRA) anchors immediate capacity.

The current mapping is:

```text
GSYS SYSTEM_ONLN_TOTAL -> online_capacity_mw
```

Its definition and unit require confirmation.

In the no-action scenario, current TRA is held across the horizon.

### 3.4 Spin and Corrected System Spin

The current imported field is:

```text
GSYS SYSTEM_CORRECTED_SPIN_TOTAL -> spinning_reserve_mw
```

Corrected System Spin remains separate observed context.

Do not reconstruct it from TRA minus demand.

The probability calculation currently uses TRA and required reserve.

Corrected System Spin affects reasons and context.

Its exact production role requires confirmation.

### 3.5 Required reserve

The current default is approximately:

```text
30 MW
```

This value is configurable.

It is `PROTOTYPE_UNCONFIRMED`.

T&TEC must approve the reserve policy.

## 4. No-Action Calculation

For each forecast horizon:

```text
forecast_tra_mw = current_quality_accepted_tra_mw
```

```text
projected_reserve_mw =
    forecast_tra_mw - forecast_demand_mw
```

```text
reserve_surplus_mw =
    projected_reserve_mw - required_reserve_mw
```

```text
reserve_deficit_mw =
    max(0, required_reserve_mw - projected_reserve_mw)
```

```text
safe_online_capacity_mw =
    forecast_tra_mw - required_reserve_mw
```

The modeled risk event is:

```text
actual_demand_mw > safe_online_capacity_mw
```

Equivalent reserve form:

```text
forecast_tra_mw - actual_demand_mw < required_reserve_mw
```

## 5. Continuous Risk Score

Version 1 assumes:

```text
actual_demand_mw ~
    Normal(forecast_demand_mw, forecast_uncertainty_mw)
```

For each horizon:

```text
z =
    (safe_online_capacity_mw - forecast_demand_mw)
    / forecast_uncertainty_mw
```

```text
generation_need_probability =
    1 - NormalCDF(z)
```

The engine returns the raw value from 0 through 1.

The dashboard can show the same value from 0 through 100 percent.

The score is continuous.

Status bands are discrete labels applied after the calculation.

The engine does not round the raw probability to only 0 or 1.

Very large positive or negative margins can still produce values close to 0 or
1 under the normal distribution.

The uncertainty floor reduces false certainty.

Production calibration must verify that the distribution and uncertainty are
credible.

## 6. Forecast Uncertainty

The risk engine resolves uncertainty from:

1. Horizon-specific residual uncertainty.
2. A valid forecast confidence interval.
3. Historical MAE or RMSE fallback evidence.

The demand model uses:

- Residual standard deviation.
- MAE and RMSE floors.
- Empirical absolute errors.
- Demand-relative floor.
- Horizon floor.

If no positive and finite uncertainty exists, risk is unavailable.

Do not report false confidence.

## 7. Capacity Shortfall

Expected shortfall uses the normal tail above safe capacity.

Conservative shortfall uses the forecast upper bound:

```text
conservative_shortfall_mw =
    max(0, forecast_upper_mw - safe_online_capacity_mw)
```

The risk response also returns:

- Online headroom.
- Reserve-adjusted headroom.
- Expected shortfall.
- Conservative shortfall.
- Reserve surplus.
- Reserve deficit.

## 8. Demand Ramp

For each horizon:

```text
demand_ramp_mw_per_hour =
    (forecast_demand_mw - current_demand_mw)
    / horizon_hours
```

The ramp affects:

- Risk reasons.
- Time to exposure.
- Lead-time assessment.

The current probability formula uses forecast demand and uncertainty directly.

It does not add a separate ramp multiplier.

## 9. Highest Risk Time

The engine evaluates every available horizon.

The headline result selects:

1. Highest probability.
2. Largest conservative shortfall as a tie breaker.
3. Earlier horizon as the final tie breaker.

The dashboard calls this `Highest Risk Time`.

It is not necessarily the highest demand time.

## 10. Current Status Bands

| Capacity status | Current threshold | Status |
| --- | ---: | --- |
| Normal | Below 0.20 | Prototype |
| Watch | 0.20 or higher | Prototype |
| Prepare Generation | 0.50 or higher | Prototype |
| Add Generation | 0.80 or higher | Prototype |

The compatibility API also exposes:

- LOW.
- MEDIUM.
- HIGH.
- UNAVAILABLE.

T&TEC must approve all thresholds and labels.

## 11. Data Freshness and Quality

The risk result must be unavailable when required evidence is:

- Missing.
- Non-finite.
- Negative where a non-negative value is required.
- Stale.
- Bad quality.
- Misaligned.

Current TRA must be:

- Present.
- Positive.
- Quality accepted.
- Within the configured age limit.

The engine also returns quality warnings for:

- Unavailable Corrected System Spin.
- Unverified TA-to-startable-capacity mapping.
- Degraded weather or grid data.
- Unconfirmed policy.
- Held-current-TRA scenario.

Do not replace missing live values with mock values.

## 12. Risk Drivers and Reason Codes

The current API returns structured drivers with:

- `label`.
- `direction`.
- `category`.

Directions are:

- `INCREASES_RISK`.
- `REDUCES_RISK`.
- `QUALITY_WARNING`.
- `CONTEXT`.

Current categories include:

- `CAPACITY`.
- `UNCERTAINTY`.
- `RESERVE`.
- `WEATHER`.
- `DEMAND`.
- `AVAILABLE_CAPACITY`.
- `DATA_QUALITY`.
- `POLICY`.
- `METHOD`.
- `TRA_SCENARIO`.

These category values act as current reason codes.

A formal, versioned reason-code registry is not implemented.

## 13. Factors Considered

| Factor | Current treatment | Status |
| --- | --- | --- |
| Forecast demand | Probability mean | Implemented |
| Available capacity or TA | Context and startable-headroom check | Implemented; semantics require confirmation |
| Running capacity or TRA | No-action capacity anchor | Implemented; semantics require confirmation |
| Corrected System Spin | Separate reason and context | Implemented; policy role requires confirmation |
| Required reserve | Subtracted from TRA | Implemented with prototype value |
| Forecast uncertainty | Probability spread | Implemented |
| Demand ramp | Returned as evidence and lead-time context | Implemented |
| Data freshness | Can make planning unavailable | Implemented |
| Data quality | Can make risk unavailable or add warnings | Implemented |
| Startup lead time | Controls expected-online time and deadline | Implemented with prototype values |
| Generator capacity | Configurable aggregate blocks | Implemented with unconfirmed values |
| Unit status | No approved unit roster or tags | Proposed |
| Maintenance restrictions | Not represented | Proposed |

## 14. Suggestion Flow

```mermaid
flowchart LR
    Forecast["Demand Forecast and Uncertainty"]
    Capacity["Current Quality-Accepted TRA"]
    Risk["Continuous No-Action Generation Need"]
    Policy["Configurable Reserve and Status Policy"]
    Planner["Aggregate Capacity Planner"]
    Suggestion["Machine-Generated Advisory Suggestion"]
    Operator["Control Engineer Review"]
    Procedure["Approved Manual Operating Procedure"]
    Equipment["Generation Equipment"]

    Forecast --> Risk
    Capacity --> Risk
    Policy --> Risk
    Risk --> Planner
    Policy --> Planner
    Planner --> Suggestion
    Suggestion --> Operator
    Operator --> Procedure
    Procedure --> Equipment
    Suggestion --x|"no command path"| Equipment
```

## 15. Machine-Generated Suggestion

The current planner:

1. Starts with the no-action risk profile.
2. Finds the first horizon at or above the Watch threshold.
3. Loads enabled aggregate block definitions.
4. Enumerates feasible block-count combinations.
5. Applies each block only after its lead time.
6. Rejects a plan above current TA-minus-TRA headroom when that headroom is available.
7. Scores each plan by threshold violations, total capacity, risk area, count,
   and lead time.
8. Selects the smallest plan that improves modeled risk.
9. Returns the plan as advisory only.

The plan does not change baseline risk.

The plan creates a separate hypothetical post-plan risk.

## 16. Small Generation Advisory

The requested operating concept is approximately:

- Two units.
- Approximately 15 MW per unit.
- Approximately 20-minute startup time.

All values require operational confirmation.

The current code default is different:

- Three startable aggregate small blocks.
- 15 MW per block.
- 20-minute startup lead.
- `UNCONFIRMED` verification status.

This mismatch requires a decision.

Do not state that two or three physical units are available until T&TEC
confirms the roster.

The small-set advisory should consider:

- Verified startable count.
- Unit status.
- Maintenance restrictions.
- TA-minus-TRA headroom.
- Startup and synchronization time.
- Required capacity.
- First risk horizon.

Unit status and maintenance restrictions are not implemented.

## 17. Heavy Generation Advisory

The requested concept is approximately:

- 60 through 120 MW per unit.
- Approximately one-hour startup time.

All values require operational confirmation.

The current code:

- Uses a 60-minute lead-time default.
- Leaves the heavy-capacity list empty.
- Marks heavy capacity `UNCONFIGURED`.
- Suppresses MW-specific heavy suggestions until capacities are configured.

This fail-safe behavior is implemented.

The final design must include:

- Approved capacity for each eligible block.
- Startable status.
- Maintenance status.
- Fuel or operating restriction.
- Startup and synchronization time.
- Ramp profile.
- Minimum run and down time.

These utility fields are not implemented.

## 18. Planned Capacity

For a proposed plan:

```text
planned_tra(t) =
    current_observed_tra
    + sum(block_capacity that is expected online by t)
```

```text
planned_reserve(t) =
    planned_tra(t) - forecast_demand(t)
```

A block contributes no capacity before `expected_online_at`.

If a proposed block should already be online but current TRA has not changed,
the planner marks the action for verification.

It does not double-count the block.

## 19. Required TRA for Target Risk

For target probability `p`:

```text
required_tra =
    required_reserve
    + forecast_demand
    + z(1 - p) * forecast_sigma
```

```text
additional_capacity =
    max(0, required_tra - planned_tra)
```

The current planner uses the Watch threshold as the target probability.

That policy requires approval.

## 20. Time to Shortfall and Deadlines

The planner returns:

- First unprotected horizon.
- First unprotected time.
- Start-by time.
- Expected-online time.
- Interim unmitigated risk.
- Residual capacity need.
- Post-plan risk.

Conceptually:

```text
start_by =
    first_at_risk_time - startup_lead_time
```

When the deadline is at or before the issue time, the response marks urgent
operator review.

## 21. Advisory Text

Current recommendation concepts include:

- `NO ACTION REQUIRED`.
- `MONITOR CONDITIONS`.
- `PREPARE ADDITIONAL GENERATION`.
- `ADDITIONAL GENERATION MAY BE REQUIRED`.
- `DATA UNAVAILABLE`.

The capacity planner also returns a machine-generated system suggestion and its
basis.

The dashboard must show:

```text
ADVISORY ONLY - MANUAL OPERATOR ACTION REQUIRED
```

Use API values.

Do not hard-code an operating command in the frontend.

## 22. Operator Decision and Execution

The operator must:

1. Verify current demand, TRA, TA, and Corrected System Spin.
2. Verify source freshness and quality.
3. Review forecast uncertainty.
4. Review the first risk horizon.
5. Verify unit status and restrictions outside WGDSS.
6. Compare the suggestion with approved procedures.
7. Accept, modify, or reject the suggestion.
8. Execute any approved action through authorized systems.
9. Verify the resulting TRA change.

WGDSS has no command or acknowledgement path.

## 23. Failure Rules

Return unavailable risk or planning when:

- Current TRA is missing.
- Current TRA is stale.
- Current TRA quality is rejected.
- Forecast demand is missing.
- Forecast uncertainty is invalid.
- Source times do not align.
- The policy configuration is invalid.

Do not substitute:

- TA for TRA.
- Corrected System Spin for TRA.
- Mock unit totals for missing live TRA.
- Future observed TRA.
- Proposed capacity before its lead time.

The compatibility response currently uses a numeric zero with an
`UNAVAILABLE` status in some failure paths.

The dashboard must not interpret that numeric value as zero operational risk.

This API design should be reviewed.

## 24. Validation

Current tests cover:

- Probability monotonicity.
- Probability thresholds.
- Missing uncertainty.
- Missing, bad, or stale TRA.
- Horizon selection.
- Startup lead times.
- Post-plan risk.
- Startable-count limits.
- Unconfigured heavy capacity.
- Expired plan context.
- No double counting.
- What-if evaluation.
- Chronological risk backtest.

Run:

```powershell
.\venv\Scripts\python.exe -m pytest -q `
  tests/test_risk_probability_engine.py `
  tests/test_capacity_planning_service.py `
  tests/test_capacity_plan_api.py `
  tests/test_recommendation_engine.py
```

Production validation must also cover:

- Approved reserve policy.
- Approved unit roster.
- Unit-status loss.
- Maintenance restrictions.
- Extreme ramp events.
- Probability calibration by horizon.
- Brier score and calibration error.
- Operator acceptance.

## 25. Required Confirmations

Confirm:

1. Demand source and unit.
2. TA definition and unit.
3. TRA definition and unit.
4. Corrected System Spin definition and unit.
5. Required reserve policy.
6. Risk status bands.
7. Probability method.
8. Small-unit count and capacity.
9. Small-unit startup and synchronization time.
10. Heavy-unit count and capacity.
11. Heavy-unit startup and synchronization time.
12. Unit-status tags and states.
13. Maintenance restrictions.
14. Ramp constraints.
15. Minimum run and down times.
16. Shutdown rules.
17. Operator review and acknowledgement process.
18. Escalation and alarm policy.
