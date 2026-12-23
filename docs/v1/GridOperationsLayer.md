# Grid Operations Layer

## 1. Purpose

The Grid Operations layer presents grid evidence to a Control Engineer.

It combines:

- Current grid state.
- Forecast demand.
- Capacity risk.
- Advisory generation suggestions.

WGDSS is a read-only decision-support system.

WGDSS does not start, stop, dispatch, acknowledge, or control equipment.

## 2. Status Terms

| Term | Meaning |
| --- | --- |
| Implemented | The repository contains the function and tests cover its main path. |
| Partially implemented | The repository contains part of the function. A production element is missing. |
| Demonstration or mock | The function supports replay, tests, or demonstrations only. |
| Proposed | The function is a future design. |
| Requires confirmation | T&TEC or OSI information is required. |

## 3. Operational Stages

Keep these stages separate.

```mermaid
flowchart LR
    Acquisition["1. Data Acquisition"]
    Forecast["2. Demand Forecasting"]
    Risk["3. Capacity-Risk Calculation"]
    Suggestion["4. Suggestion Generation"]
    Review["5. Operator Review"]
    Execution["6. Approved Operational Execution"]

    Acquisition --> Forecast
    Acquisition --> Risk
    Forecast --> Risk
    Risk --> Suggestion
    Suggestion --> Review
    Review --> Execution
```

### 3.1 Data acquisition

Providers retrieve or generate grid data.

Current providers include:

- A deterministic mock provider.
- A periodic SCADA export provider.
- An isolated Excel snapshot provider for experiments.
- A disabled historian boundary.

The current repository has no live SCADA or OSI transport.

### 3.2 Forecasting

The fitted demand model estimates demand for +1 hour through +6 hours.

The runtime service must use a frozen model package.

The runtime service must not train or refit a model.

See [ForecastingAndMLDesign.md](ForecastingAndMLDesign.md).

### 3.3 Risk calculation

The risk engine compares forecast demand and uncertainty with current Total
Running Availability (TRA) and the configured reserve target.

The output is a continuous generation-need probability.

The current policy values are prototype values.

### 3.4 Suggestion generation

The capacity planner evaluates aggregate start blocks.

It uses startup lead time and forecast risk.

Its output is a hypothetical plan.

It does not represent a command or an approved dispatch instruction.

### 3.5 Operator review

The Control Engineer reviews:

- Source and timestamp.
- Data quality and freshness.
- Forecast demand and uncertainty.
- Baseline risk.
- Suggested capacity.
- Startup deadline.
- Warnings and reasons.

The repository does not store an operator acknowledgement or override.

### 3.6 Operational execution

Operational execution is outside WGDSS.

An approved operating procedure and an authorized operator control generation
equipment.

No WGDSS API route writes to SCADA, OSI, or generation equipment.

## 4. Current Code Locations

| Function | Repository location |
| --- | --- |
| Provider interface | `backend/app/providers/grid_provider.py` |
| Provider selection | `backend/app/providers/grid_provider_factory.py` |
| Grid normalization | `backend/app/services/grid_service.py` |
| Mock grid provider | `backend/app/providers/mock_grid_provider.py` |
| Periodic SCADA export provider | `backend/app/providers/batch_scada_grid_provider.py` |
| Excel experiment provider | `backend/app/providers/excel_snapshot_scada_provider.py` |
| Disabled historian boundary | `backend/app/providers/historian_grid_provider.py` |
| Grid API schema | `backend/app/schemas/grid.py` |
| Forecast model | `backend/app/services/demand_forecast_model_service.py` |
| Risk engine | `backend/app/services/risk_probability_engine.py` |
| Capacity planner | `backend/app/services/capacity_planning_service.py` |
| Recommendation compatibility service | `backend/app/services/recommendation_engine.py` |
| Dashboard aggregation | `backend/app/services/dashboard_service.py` |
| Grid Operations workspace | `frontend/src/pages/Dashboard.tsx` |
| Risk timeline | `frontend/src/components/RiskTimelineChart.tsx` |
| Generation-need gauge | `frontend/src/components/ProbabilityGauge.tsx` |

## 5. Grid Provider Contract

`GridProvider` defines:

```text
get_grid_status()
get_generation_status()
```

`GridStatusResponse` normalizes aggregate grid values.

`GenerationUnitResponse` normalizes optional unit values.

Application services depend on this contract.

They must not depend on one source implementation.

## 6. Provider Implementations

| Provider | `GRID_PROVIDER` value | Current status | Behavior |
| --- | --- | --- | --- |
| `MockGridProvider` | `mock` | Demonstration or mock | Returns deterministic aggregate and unit values |
| `BatchScadaGridProvider` | `batch` or `batch_scada_export` | Partially implemented | Returns the latest complete and quality-accepted imported snapshot |
| `ExcelSnapshotScadaProvider` | Not selected by the main factory | Implemented experiment | Reads one immutable Excel, CSV, or ZIP snapshot |
| `HistorianGridProvider` | `historian` | Proposed and disabled | Rejects use because no approved transport exists |
| Reserved live SCADA provider | `scada` | Not implemented | Factory rejects selection |

The batch provider returns no unit rows.

The five aggregate trend exports do not contain an approved unit roster.

## 7. Grid Data Inventory

| Item | Current source or calculation | Status | Production requirement |
| --- | --- | --- | --- |
| Current demand | `current_demand_mw` | Implemented | Confirm source tag, definition, and unit |
| Total Available (TA) | `total_available_capacity_mw` | Implemented aggregate field | Confirm official definition and unit |
| Total Running Availability (TRA) | `current_generation_mw` in the grid response | Implemented aggregate field | Confirm official definition and unit |
| Corrected System Spin | `spinning_reserve_mw` | Implemented when supplied | Confirm tag, definition, unit, and policy use |
| Unit availability | `available_capacity_mw` per unit | Mock only | Supply approved roster and tags |
| Unit running status | `status` and `current_output_mw` per unit | Mock only | Supply digital-state mapping and quality rules |
| Planned outages | No field or table | Proposed | Define source, dates, scope, owner, and approval |
| Forced outages | No field or table | Proposed | Define event source, state mapping, and audit rule |
| Maintenance restrictions | No field or table | Proposed | Define derates, prohibited starts, and effective times |
| Forecast demand | Direct +1h through +6h forecast | Implemented | Approve model release and accuracy limits |
| Forecast capacity shortfall | Conservative and expected shortfall fields | Implemented | Approve reserve policy and thresholds |
| Time to shortfall | Earliest insufficient horizon and deadline | Implemented | Approve operating meaning |
| Suggested generation class | Fast-start or heavy compatibility class and aggregate plan | Partially implemented | Approve roster and class rules |
| Startup lead time | Configured per aggregate block | Implemented with prototype values | Confirm each approved block |
| Risk | Continuous generation-need probability | Implemented with prototype policy | Validate and approve calibration |
| Confidence | Forecast confidence, interval, and source evidence | Implemented | Approve acceptance limits |
| Data freshness | Source time, receive time, age, and stale flags | Partially implemented | Approve per-field stale limits |
| Data quality | Grid quality and missing fields | Implemented | Approve OSI quality mapping |
| Operator acknowledgement | No record or API | Proposed | Define identity, event, time, and workflow |
| Operator override | No record or API | Proposed | Define reason, authority, duration, and review |
| Reason codes | Driver categories and text | Partially implemented | Define stable controlled codes |
| Audit history | Import, forecast, and recommendation evidence exists | Partially implemented | Add an operator-action audit ledger |

## 8. TA, TRA, and Spin

The current prototype interpretation is:

- TA is available-capacity context.
- TRA is immediate running-capacity context.
- Corrected System Spin is a separate observed SCADA quantity.

These definitions require T&TEC confirmation.

WGDSS does not calculate Corrected System Spin as TRA minus demand.

The grid service calculates this analytical margin:

```text
reserve_margin_percent =
    (TA - current demand) / current demand * 100
```

This calculation is not an approved utility definition.

The capacity-risk engine uses current accepted TRA and the configured reserve
target.

## 9. Unit Availability and Running Status

The normalized unit schema includes:

- Station name.
- Unit name.
- Fuel type.
- Available capacity.
- Current output.
- Status.
- Dispatchable flag.
- Observation time.
- Quality.
- Source tag.

The mock provider supplies these fields.

The batch provider does not supply them.

Do not infer unit values by dividing an aggregate TA or TRA total.

Before production, T&TEC must supply:

- Approved unit identifiers.
- Rated and derated capacity.
- Running and available state definitions.
- Dispatch eligibility.
- Source tags or Asset Framework attributes.
- Digital-state mapping.
- Quality rules.
- Observation frequency.

## 10. Outages and Maintenance

Planned outages, forced outages, and maintenance restrictions are not
implemented.

A future record should contain:

- Record identifier.
- Station and unit identifier.
- Restriction type.
- Start time.
- End time.
- Available capacity effect.
- Start restriction.
- Source.
- Source revision.
- Quality.
- Entered by.
- Approved by.
- Reason code.
- Created and changed times.

The capacity planner must exclude an unavailable or restricted block.

Do not implement this exclusion until the source and operating rules are
approved.

## 11. Forecast and Capacity Evidence

For each horizon, the API can provide:

- Forecast timestamp.
- Forecast demand.
- Forecast uncertainty.
- Forecast bounds.
- Current TRA held.
- Required reserve.
- Projected reserve.
- Expected shortfall.
- Conservative shortfall.
- Demand ramp.
- Capacity status.
- Generation-need probability.
- Startup lead time.
- Decision deadline.
- Source and model evidence.

The highest-risk horizon identifies the most urgent modeled point.

It is not always the point with the highest forecast demand.

## 12. Suggested Generation

The current planner uses aggregate blocks.

The default small block is:

- 15 MW.
- 20-minute lead time.
- Three startable blocks.
- `UNCONFIRMED` status.

The project requirement also refers to approximately two 15 MW units.

This conflicts with the current default.

T&TEC must confirm the roster.

Heavy capacity is unconfigured.

The current 60-minute heavy lead time is unconfirmed.

The planner must not give a heavy MW recommendation until approved capacities
exist.

## 13. Data Freshness and Quality

Every operational display should identify:

- Data mode.
- Source provider.
- Observation time.
- Availability time.
- Receive time when available.
- Age.
- Stale status.
- Quality.
- Missing fields.
- Model issue time.

The current dashboard displays part of this evidence.

The exact stale limits remain configurable prototype values.

Missing or bad TRA makes capacity risk unavailable.

Production mode must not replace missing grid data with mock values.

## 14. Current Grid Operations Workspace

`Dashboard.tsx` builds the workspace.

The top row shows:

- Total demand.
- Total generation or TRA.
- Available capacity.
- Corrected System Spin.
- Grid status.

The lower area shows:

- Station dispatch when unit rows exist.
- Unit readiness when unit rows exist.
- TRA-demand gap.
- Corrected System Spin.
- Spin adjustment.
- Source provider.

When unit rows do not exist, the workspace shows an unavailable message.

Mock unit rows must keep a simulated label.

## 15. Operator Acknowledgement and Override

These functions are proposed.

They are not present in the current API or database.

An acknowledgement should record:

- Advisory identifier.
- Operator identity.
- Acknowledgement time.
- Displayed data version.
- Displayed model version.
- Displayed policy version.

An override should also record:

- Selected decision.
- Reason code.
- Free-text note when allowed.
- Effective time.
- Expiry time when applicable.
- Supervisor review when required.

An acknowledgement must not send a control command.

An override must not send a control command.

## 16. Audit History

The current repository stores:

- Source hashes.
- SCADA import evidence.
- Forecast evidence.
- Model evidence.
- Risk and recommendation records.
- Isolated experiment reports.

It does not provide one complete operator decision ledger.

A future ledger should link:

- Source snapshot.
- Forecast issue.
- Risk calculation.
- System suggestion.
- Operator acknowledgement.
- Operator override.
- Final external action reference.
- Post-event review.

The external action reference must not imply that WGDSS executed the action.

## 17. Future Operational Support

### 17.1 Unit commitment

Proposed.

This requires an approved unit roster, operating constraints, costs, and
commitment policy.

### 17.2 Dispatch planning

Proposed.

This requires approved dispatch limits, ramp rates, fuel constraints, and
network restrictions.

### 17.3 Outage scheduling

Proposed.

This requires an approved outage source, workflow, and owner.

### 17.4 Reserve checks

Partially implemented at aggregate level.

Production use requires approved reserve definitions and thresholds.

### 17.5 What-if analysis

Partially implemented.

`POST /api/v1/capacity-plan/evaluate` evaluates aggregate starts.

The endpoint is stateless and advisory.

### 17.6 Operator notes

Proposed.

### 17.7 Acknowledgements

Proposed.

### 17.8 Overrides

Proposed.

### 17.9 Post-event review

Proposed.

Current replay and forecast evidence can support a future review workflow.

## 18. Failure Behavior

| Failure | Required behavior | Current behavior |
| --- | --- | --- |
| Unsupported provider | Reject configuration | Implemented |
| Historian selected without transport | Fail closed | Implemented |
| Batch data absent | Report unavailable | Implemented |
| Batch data stale | Report stale or unavailable | Partially implemented |
| Missing critical grid fields | Reject the grid status | Implemented |
| Missing Corrected System Spin | Mark it unavailable; do not derive it | Implemented |
| Missing TRA | Make capacity risk unavailable | Implemented |
| Missing unit roster | Hide unit guidance | Implemented for batch provider |
| Missing outage data | Do not claim outage awareness | Implemented by omission |
| Mock mode | Show a simulated label | Implemented in dashboard metadata |

## 19. Security Boundary

The future integration must:

- Use read-only source permissions.
- Use least privilege.
- Prevent write methods.
- Prevent browser access to the OT network.
- Validate source identity and certificates.
- Log reads and failures.
- Fail closed.

See [SCADAIntegrationGuide.md](SCADAIntegrationGuide.md),
[OSIIntegrationGuide.md](OSIIntegrationGuide.md), and
[SecurityGuide.md](SecurityGuide.md).

## 20. Tests

Current tests cover:

- Grid normalization.
- Mock provider behavior.
- Batch provider behavior.
- Historian fail-closed behavior.
- Risk calculations.
- Capacity-plan calculations.
- Capacity-plan API behavior.
- Dashboard aggregation.
- Grid Operations tab navigation.

Missing tests include:

- Approved live unit status.
- Planned and forced outages.
- Maintenance restrictions.
- Operator acknowledgements.
- Operator overrides.
- Operator audit history.
- OSI contract behavior.

## 21. Required Confirmations

T&TEC must confirm:

1. Demand definition, source, and unit.
2. TA definition, source, and unit.
3. TRA definition, source, and unit.
4. Corrected System Spin definition, source, unit, and policy use.
5. Unit roster and status tags.
6. Generator capacities and derates.
7. Startup, synchronization, ramp, and shutdown times.
8. Planned and forced outage sources.
9. Maintenance restrictions.
10. Reserve policy.
11. Risk thresholds.
12. Suggestion classes.
13. Stable reason codes.
14. Stale-data limits.
15. Quality mapping.
16. Operator acknowledgement workflow.
17. Operator override authority.
18. Audit retention.
19. Named owners and approvers.

## 22. Proposed Ownership

| Area | Proposed owner |
| --- | --- |
| Provider contract | `<BACKEND_APPLICATION_OWNER>` |
| SCADA and OSI mapping | `<OT_OSI_INTEGRATION_OWNER>` |
| Grid semantics | `<CONTROL_ENGINEERING_OWNER>` |
| Unit roster and outages | `<GENERATION_OPERATIONS_OWNER>` |
| Forecast model | `<FORECAST_MODEL_OWNER>` |
| Risk policy | `<CONTROL_ENGINEERING_POLICY_OWNER>` |
| Operator workflow | `<CONTROL_ROOM_PROCESS_OWNER>` |
| Audit records | `<DATA_GOVERNANCE_OWNER>` |
| Frontend workspace | `<FRONTEND_APPLICATION_OWNER>` |
| Security boundary | `<CYBERSECURITY_OWNER>` |
