# Not-Implemented Register

Release: `v1.0-handover-rc1`

Last updated: 2026-08-03

## 1. Purpose

This register is the single authoritative list of WGDSS functions that are
**NOT IMPLEMENTED** at this handover.

This handover is an **integration-ready package for a program that is not
finished**. It is not a completed product handover, and it is not an
operational commissioning package.

The most important unfinished areas are:

1. Live SCADA integration.
2. AspenTech OSI / PI historian integration.
3. Production security, hosting, and operations.

Every item below must have a named owner before the receiving team accepts the
transfer. An item with no named owner is an unaccepted item.

Do not treat any `NOT IMPLEMENTED` item as deferred detail. Each one is work
that a later project phase must complete.

## 2. How To Read This Register

| Label | Meaning |
| --- | --- |
| `NOT IMPLEMENTED` | No source code exists for this function. It cannot be enabled by configuration. |
| `NOT IMPLEMENTED (BOUNDARY ONLY)` | An interface, configuration key, or fail-closed stub exists. No working transport, logic, or data path exists behind it. |
| `PARTIAL` | Working source code exists for part of the function. A required production element is missing. |
| `PROTOTYPE UNCONFIRMED` | Working source code exists. The value, threshold, or mapping it uses is a project placeholder that T&TEC has not approved. |
| `NOT VERIFIED` | Source code exists and may be correct. It has never been executed against the production technology. |

`NOT IMPLEMENTED` never means "broken". It means the receiving team must build
it.

## 3. Owner Assignment

Every table in this register has an `Owner` column.

`<UNASSIGNED>` means no person has accepted the item.

Replace `<UNASSIGNED>` with a person's name, their organisation, and the date
they accepted the item. Record the same value in
[HandoverChecklist.md](HandoverChecklist.md) section 20.

The role shown in the `Accountable role` column is the proposed owning
function. It is a recommendation, not an assignment.

Do not close this register until every row has a name and a date.

## 4. Scope Statement

### 4.1 What this release contains

- A working advisory dashboard, API, database schema, and migration chain.
- Historical SCADA trend-export import, alignment, replay, and provenance.
- A leakage-safe demand forecasting pipeline and one frozen, hash-pinned model
  artifact in the `TECHNICALLY_VALIDATED_PROTOTYPE` state.
- Continuous capacity-risk probability and advisory capacity planning.
- Documented read-only integration contracts for SCADA and OSI.
- A backend and frontend automated test suite and a CI workflow.

### 4.2 What this release does not contain

- Any live connection to a T&TEC SCADA system.
- Any connection to an AspenTech OSI or AVEVA PI historian.
- Any authentication, authorization, or user identity.
- Any production hosting, TLS, secrets management, monitoring, or backup.
- Any approved T&TEC engineering value for reserve, thresholds, capacities,
  units, quality codes, or forecast acceptance limits.
- Any operational, security, or model approval.

### 4.3 Permanent scope boundary

WGDSS is advisory. It has no command, setpoint, acknowledgement, start, stop,
or control endpoint, and this release does not add one.

Any future write or control capability is a separate authorized project. It
requires hazard analysis, interlocks, role separation, and formal OT testing.
It is outside WGDSS scope and is not covered by this register.

## 5. SCADA Integration — NOT IMPLEMENTED

No live SCADA connector exists. `GRID_PROVIDER=scada` fails closed by design.

What exists today is **file-based historical import**: an operator supplies an
exported CSV, ZIP, or Excel trend file, and WGDSS ingests it. That is not a
telemetry feed.

| ID | Capability | Status | What exists today | Required to complete | Accountable role | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| NI-SC-01 | Live SCADA data path | `NOT IMPLEMENTED (BOUNDARY ONLY)` | `GRID_PROVIDER=scada` selection that fails closed | Approve a read-only interface, then build and test the connector | OT and Control Engineering | `<UNASSIGNED>` |
| NI-SC-02 | Integration method selection | `NOT IMPLEMENTED` | Candidate methods documented in `SCADAIntegrationGuide.md` | Select one of: replicated historian, scheduled export, read-only API, read-only database view, OPC UA, ICCP, or message queue | OT and Control Engineering | `<UNASSIGNED>` |
| NI-SC-03 | Approved tag mapping | `PROTOTYPE UNCONFIRMED` | Five June 2026 export tags ingested verbatim | Confirm the production tag names, point identifiers, and owners | Control Engineering | `<UNASSIGNED>` |
| NI-SC-04 | Engineering units | `PROTOTYPE UNCONFIRMED` | MW and degrees Celsius assumed; source unit recorded as unconfirmed | Supply point engineering-unit metadata and approved display precision | Control Engineering | `<UNASSIGNED>` |
| NI-SC-05 | Source timezone contract | `PROTOTYPE UNCONFIRMED` | `America/Port_of_Spain` assumed | Confirm export and historian timestamp behaviour, including DST policy | SCADA data owner | `<UNASSIGNED>` |
| NI-SC-06 | Interval semantics | `PROTOTYPE UNCONFIRMED` | Rows treated as interval summaries; `Avg Value` used | Confirm native scan rate, compression, deadband, and export aggregation rules | SCADA data owner | `<UNASSIGNED>` |
| NI-SC-07 | Stale-data and freshness limits | `PROTOTYPE UNCONFIRMED` | Configurable prototype limits | Approve per-field and per-provider stale limits and the alarm behaviour | Control-room process owner | `<UNASSIGNED>` |
| NI-SC-08 | Source watermark and revision handling | `PARTIAL` | Content hashes and watermarks for file ingestion | Define live event identity, revision identity, and backfill policy | SCADA data owner | `<UNASSIGNED>` |
| NI-SC-09 | Connection recovery and circuit breaker | `NOT IMPLEMENTED` | Design requirement only | Approve bounded retry, backoff, and recovery policy | Platform team | `<UNASSIGNED>` |
| NI-SC-10 | Read-only permission proof | `NOT IMPLEMENTED` | No live identity exists to test | Execute and record a negative write-permission test against the approved interface | OT security | `<UNASSIGNED>` |
| NI-SC-11 | Unit status, outage, and derate inputs | `NOT IMPLEMENTED` | Aggregate TA and TRA only | Supply unit-level status tags, digital state sets, planned and forced outage sources, and maintenance restrictions | Generation Operations | `<UNASSIGNED>` |
| NI-SC-12 | Stale-data alarm routing | `NOT IMPLEMENTED` | Dashboard text warning only | Select alert destination, escalation path, and acknowledgement rule | Site reliability team | `<UNASSIGNED>` |

Detail: [SCADAIntegrationGuide.md](SCADAIntegrationGuide.md),
[SCADA_OSI_CONFIRMATION_REGISTER.md](SCADA_OSI_CONFIRMATION_REGISTER.md).

## 6. OSI / AVEVA PI Integration — NOT IMPLEMENTED

The historian provider is a **fail-closed boundary with no transport**. It
cannot be activated by configuration. A backend test asserts that it stays
disabled.

No OSI endpoint, credential format, point model, or query contract has been
invented by this project. Nothing about the production historian is assumed.

| ID | Capability | Status | What exists today | Required to complete | Accountable role | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| NI-OSI-01 | Historian transport | `NOT IMPLEMENTED (BOUNDARY ONLY)` | Disabled provider; `GRID_PROVIDER=historian` fails closed | Build the approved read-only client after NI-OSI-02 and NI-OSI-03 close | Platform and OT engineering | `<UNASSIGNED>` |
| NI-OSI-02 | Product and version confirmation | `NOT IMPLEMENTED` | Version-neutral architecture only | Confirm OSI or AVEVA PI product, version, support status, and system owner | OSI system owner | `<UNASSIGNED>` |
| NI-OSI-03 | Read-only interface selection | `NOT IMPLEMENTED` | PI Web API, PI SQL, OPC UA, REST, database view, and export documented as candidates | Select and approve exactly one interface | OSI system owner and OT security | `<UNASSIGNED>` |
| NI-OSI-04 | Service identity and authentication | `NOT IMPLEMENTED` | Blank disabled configuration | Approve a dedicated least-privilege read-only service identity and its authentication method | Cybersecurity and OSI owner | `<UNASSIGNED>` |
| NI-OSI-05 | Point or Asset Framework allowlist | `NOT IMPLEMENTED` | No mapping | Supply the AF database, element paths, attributes, data references, and the permitted point list | OSI system owner | `<UNASSIGNED>` |
| NI-OSI-06 | Quality-code mapping | `PROTOTYPE UNCONFIRMED` | `Good`→`good`, `Questionable`→`uncertain`, `Other`→`unknown`; raw value retained | Supply the authoritative OSI quality-code meanings and the approved modelling policy for each | Control Engineering and OSI owner | `<UNASSIGNED>` |
| NI-OSI-07 | Retrieval mode per field | `NOT IMPLEMENTED` | Current files are interval summaries | Approve recorded, interpolated, or summary retrieval for each WGDSS field | Control Engineering | `<UNASSIGNED>` |
| NI-OSI-08 | Digital state mapping | `NOT IMPLEMENTED` | No mapping | Supply unit-status points and their state sets | Control Engineering | `<UNASSIGNED>` |
| NI-OSI-09 | Certificates and trust store | `NOT IMPLEMENTED` | No production certificate | Approve issuer, trust store, renewal process, and expiry monitoring | Cybersecurity | `<UNASSIGNED>` |
| NI-OSI-10 | Firewall path and network zones | `NOT IMPLEMENTED` | No production route | Approve source, destination, port, protocol, direction, and zone crossing | OT security | `<UNASSIGNED>` |
| NI-OSI-11 | Query limits | `NOT IMPLEMENTED` | Not defined | Approve page size, time range, rate, concurrency, and timeout | OSI system owner | `<UNASSIGNED>` |
| NI-OSI-12 | OSI contract test environment | `NOT IMPLEMENTED` | Fail-closed provider test only | Provide an approved non-production OSI environment and execute the contract test list | OT and OSI owner | `<UNASSIGNED>` |
| NI-OSI-13 | Audit logging of historian reads | `NOT IMPLEMENTED` | No central audit path | Approve events, destination, retention, and access | Security Operations | `<UNASSIGNED>` |

Detail: [OSIIntegrationGuide.md](OSIIntegrationGuide.md),
[SCADA_OSI_READ_ONLY_SECURITY.md](SCADA_OSI_READ_ONLY_SECURITY.md).

Required OSI contract tests are listed in
[TestingAndValidation.md](TestingAndValidation.md) section 14. None of them
have been executed.

## 7. Security and Access Control — NOT IMPLEMENTED

The application has **no authentication and no authorization**. Every API route
is open to any caller that can reach the port. This is acceptable only for an
isolated local demonstration.

| ID | Capability | Status | What exists today | Required to complete | Accountable role | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| NI-SEC-01 | Authentication | `NOT IMPLEMENTED` | None | Select an approved identity provider and integrate it | Cybersecurity | `<UNASSIGNED>` |
| NI-SEC-02 | Authorization and roles | `NOT IMPLEMENTED` | None | Approve roles, permissions, and backend enforcement | Cybersecurity and product owner | `<UNASSIGNED>` |
| NI-SEC-03 | Service accounts | `NOT IMPLEMENTED` | None defined | Assign separate least-privilege identities per interface | Platform and OT owners | `<UNASSIGNED>` |
| NI-SEC-04 | TLS, DNS, reverse proxy | `NOT IMPLEMENTED` | Local HTTP only | Approve host names, issuer, proxy, trust, renewal, and monitoring | Cybersecurity and platform | `<UNASSIGNED>` |
| NI-SEC-05 | Secrets storage | `NOT IMPLEMENTED` | Local `.env` files | Select an approved secrets manager and a transfer process | Platform security | `<UNASSIGNED>` |
| NI-SEC-06 | Network segmentation | `NOT IMPLEMENTED` | No production design | Approve application, database, monitoring, and OT zones and the one-way access path | OT security | `<UNASSIGNED>` |
| NI-SEC-07 | Upload security | `PARTIAL` | File suffix and byte-size limits | Add identity, authorization, malware scanning, decompression limits, and retention | Cybersecurity | `<UNASSIGNED>` |
| NI-SEC-08 | Central audit logging | `NOT IMPLEMENTED` | Request logs only | Select log platform, retention, redaction, and access control | Security Operations | `<UNASSIGNED>` |
| NI-SEC-09 | Vulnerability and secret scanning | `NOT IMPLEMENTED` | Not in CI | Approve dependency, static, secret, and dynamic scan tools and gates | Cybersecurity | `<UNASSIGNED>` |
| NI-SEC-10 | Data classification | `NOT IMPLEMENTED` | Not defined | Classify SCADA, weather, model, and experiment data, then apply handling rules | Data governance | `<UNASSIGNED>` |
| NI-SEC-11 | Threat model and security review | `NOT IMPLEMENTED` | Not executed | Complete a threat model, vulnerability assessment, and incident-response plan | Cybersecurity | `<UNASSIGNED>` |

Detail: [SecurityGuide.md](SecurityGuide.md).

## 8. Production Deployment and Operations — NOT IMPLEMENTED

The repository contains a **Windows PowerShell development launcher** only. It
starts two development servers in terminal windows. It has no process
supervision, no restart policy, and no production web server.

Do not describe the launcher as a deployment.

| ID | Capability | Status | What exists today | Required to complete | Accountable role | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| NI-OPS-01 | PostgreSQL hosting | `NOT VERIFIED` | PostgreSQL-compatible SQLAlchemy configuration; SQLite used locally and in CI | Build the production instance, run the migration chain against it, and test connection pooling | Database team | `<UNASSIGNED>` |
| NI-OPS-02 | Production packaging | `NOT IMPLEMENTED` | No Dockerfile, Compose, Kubernetes manifest, systemd unit, or Windows service | Select the service runtime and static frontend host | Platform team | `<UNASSIGNED>` |
| NI-OPS-03 | Backend dependency lock | `NOT IMPLEMENTED` | Minimum-version ranges in `requirements.txt` | Produce a reproducible lock file and a patch process | Application and platform teams | `<UNASSIGNED>` |
| NI-OPS-04 | Staging environment | `NOT IMPLEMENTED` | None | Build a production-like acceptance environment | Platform team | `<UNASSIGNED>` |
| NI-OPS-05 | Central logging, metrics, alerts | `NOT IMPLEMENTED` | Local console and file logs | Select platform, retention, dashboards, alert thresholds, and routing | Site reliability team | `<UNASSIGNED>` |
| NI-OPS-06 | Backup, restore, RPO, RTO | `NOT IMPLEMENTED` | Documented procedure only; never executed against a production database | Set RPO and RTO, implement backups, and record a tested restore | Database and platform teams | `<UNASSIGNED>` |
| NI-OPS-07 | Deployment, rollback, emergency release | `NOT IMPLEMENTED` | Documented procedures only | Implement and rehearse application, model, configuration, and database rollback | Release owner | `<UNASSIGNED>` |
| NI-OPS-08 | Release approval workflow | `NOT IMPLEMENTED` | Approver placeholders in `DeploymentAndRelease.md` section 14 | Assign application, database, model, security, operator, and change approvers | Change authority | `<UNASSIGNED>` |
| NI-OPS-09 | Multi-worker capacity-plan cache | `PARTIAL` | Application-local in-process cache | Replace with a shared expiring store before running multiple API workers | Application team | `<UNASSIGNED>` |
| NI-OPS-10 | Runtime artifact handling | `PARTIAL` | Local SQLite files, logs, and experiment sessions are Git-ignored | Approve an evidence, retention, and disposal path for runtime artifacts | Repository owner and data governance | `<UNASSIGNED>` |

Detail: [DeploymentAndRelease.md](DeploymentAndRelease.md),
[ProposedProductionInfrastructure.md](ProposedProductionInfrastructure.md),
[MaintenanceAndOwnership.md](MaintenanceAndOwnership.md).

## 9. Grid Operations Inputs — NOT IMPLEMENTED

The capacity planner works on **aggregate** quantities. It has no unit-level
roster, no outage feed, and no operator workflow.

| ID | Capability | Status | What exists today | Required to complete | Accountable role | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| NI-GO-01 | Approved unit roster | `NOT IMPLEMENTED` | Mock rows only | Supply unit identifiers, capacities, tags, and owners | Generation Operations | `<UNASSIGNED>` |
| NI-GO-02 | Unit running state and availability | `NOT IMPLEMENTED` | Aggregate TA and TRA only | Approve digital states, quality rules, availability source, and derate treatment | Control Engineering and Generation Operations | `<UNASSIGNED>` |
| NI-GO-03 | Planned and forced outages | `NOT IMPLEMENTED` | No input | Approve source, schema, event states, workflow, and audit rule | Generation Operations | `<UNASSIGNED>` |
| NI-GO-04 | Maintenance restrictions | `NOT IMPLEMENTED` | No input | Approve derates, prohibited starts, and effective-time rules | Maintenance and Generation Operations | `<UNASSIGNED>` |
| NI-GO-05 | Operator acknowledgement | `NOT IMPLEMENTED` | No input | Approve identity, event record, and retention | Control-room process owner | `<UNASSIGNED>` |
| NI-GO-06 | Operator override | `NOT IMPLEMENTED` | No input | Approve authority, reason set, duration, and review | Control Engineering | `<UNASSIGNED>` |
| NI-GO-07 | Operator decision ledger | `PARTIAL` | Import and model evidence only | Define one linked decision ledger | Data governance | `<UNASSIGNED>` |
| NI-GO-08 | Stable reason codes | `PARTIAL` | Driver categories and free text | Approve a controlled reason-code register | Control Engineering | `<UNASSIGNED>` |
| NI-GO-09 | Shutdown guidance | `NOT IMPLEMENTED` | Deliberately excluded | Supply shutdown lead times, ramp-down rates, minimum run and down times, reserve rules, and a manual verification workflow | Control Engineering | `<UNASSIGNED>` |
| NI-GO-10 | Unit commitment and dispatch planning | `NOT IMPLEMENTED` | Out of current scope | Decide whether WGDSS will support these advisory functions at all | Product owner | `<UNASSIGNED>` |

Detail: [GridOperationsLayer.md](GridOperationsLayer.md).

## 10. Model Governance — NOT IMPLEMENTED

One frozen artifact exists and is hash-pinned. There is **no registry, no
approval workflow, and no drift monitoring**.

| ID | Capability | Status | What exists today | Required to complete | Accountable role | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| NI-ML-01 | Formal model approval | `NOT IMPLEMENTED` | `TECHNICALLY_VALIDATED_PROTOTYPE` state only | Define reviewers, approvers, acceptance limits, and release evidence | Model approver | `<UNASSIGNED>` |
| NI-ML-02 | Model registry or artifact store | `NOT IMPLEMENTED` | Local Git-ignored `.joblib` file | Select an approved registry or controlled artifact store with transfer verification | Platform and model owners | `<UNASSIGNED>` |
| NI-ML-03 | Approved forecast acceptance limits | `NOT IMPLEMENTED` | Prototype metrics recorded; no approved limit | Approve MAE, RMSE, MAPE, peak-error, and prediction-interval coverage limits by horizon and regime | Model approver and Control Engineering | `<UNASSIGNED>` |
| NI-ML-04 | Representative training history | `PARTIAL` | October 2025 – May 2026 training, June 2026 replay | Obtain at least twelve months of approved exports covering seasons, holidays, outages, and dispatch regimes | SCADA data owner | `<UNASSIGNED>` |
| NI-ML-05 | Permanently untouched final test period | `NOT IMPLEMENTED` | Chronological holdouts reused during development | Reserve and protect a final test period that no development pass has seen | Model approver | `<UNASSIGNED>` |
| NI-ML-06 | Drift monitoring and alarms | `NOT IMPLEMENTED` | None | Define drift metrics, thresholds, and alert routing | Model risk | `<UNASSIGNED>` |
| NI-ML-07 | Automated retraining and rollback | `NOT IMPLEMENTED` | Supervised manual scripts only | Approve schedule, authority, promotion gate, and automated rollback | Model owner | `<UNASSIGNED>` |
| NI-ML-08 | Reproducible training environment manifest | `NOT IMPLEMENTED` | Artifact stores neither the source commit nor exact dependency versions | Record source commit, dataset release identifier, and exact environment in the manifest | Application and model teams | `<UNASSIGNED>` |
| NI-ML-09 | Release metric slices | `NOT IMPLEMENTED` | WAPE, error-by-hour, and error-by-temperature-band are not calculated as release gates | Add the metrics and approve their acceptance limits | Model approver | `<UNASSIGNED>` |
| NI-ML-10 | Archived provider forecast runs | `PARTIAL` | Explicitly degraded past-observation weather baseline | Obtain archived weather forecast runs with genuine issuance timestamps | Weather data owner | `<UNASSIGNED>` |
| NI-ML-11 | Weather observation availability field | `NOT IMPLEMENTED` | Backfill sets `created_at` to the observation time | Add an availability field and obtain a supplier statement on observation latency | Application team | `<UNASSIGNED>` |

Detail: [MODEL_ARTIFACT_STATUS.md](MODEL_ARTIFACT_STATUS.md),
[ForecastingAndMLDesign.md](ForecastingAndMLDesign.md),
[HistoricalDataAndMLGuide.md](HistoricalDataAndMLGuide.md).

## 11. Test Coverage — NOT IMPLEMENTED

CI covers backend tests, the Alembic migration chain, frontend tests, and the
frontend production build. It covers nothing else.

| ID | Test type | Status | Required to complete | Accountable role | Owner |
| --- | --- | --- | --- | --- | --- |
| NI-TST-01 | PostgreSQL integration | `NOT IMPLEMENTED` | Run the schema, transaction, and pool tests against the production engine | Database and test owners | `<UNASSIGNED>` |
| NI-TST-02 | Browser end-to-end | `NOT IMPLEMENTED` | Build the eleven-step workflow suite in `TestingAndValidation.md` section 15 | Application team | `<UNASSIGNED>` |
| NI-TST-03 | Accessibility | `NOT IMPLEMENTED` | Select the standard, run the audit, and assign an acceptance owner | Product and accessibility owners | `<UNASSIGNED>` |
| NI-TST-04 | Security scanning | `NOT IMPLEMENTED` | Add dependency, static, secret, and dynamic scans as CI gates | Cybersecurity | `<UNASSIGNED>` |
| NI-TST-05 | Performance and load | `NOT IMPLEMENTED` | Approve response, concurrency, and data-volume targets, then measure | Service owner | `<UNASSIGNED>` |
| NI-TST-06 | Backup and restore | `NOT IMPLEMENTED` | Execute and record a production backup and restore | Database team | `<UNASSIGNED>` |
| NI-TST-07 | Failover | `NOT IMPLEMENTED` | Test database loss, OSI loss, certificate expiry, artifact corruption, and multi-worker cache behaviour | Site reliability team | `<UNASSIGNED>` |
| NI-TST-08 | User Acceptance Testing | `NOT IMPLEMENTED` | Define scenarios, users, and sign-off; execute with Control Engineers | Control-room UAT owner | `<UNASSIGNED>` |
| NI-TST-09 | Operational acceptance | `NOT IMPLEMENTED` | Define evidence and sign-off; execute | Operational authority | `<UNASSIGNED>` |
| NI-TST-10 | Clean-machine installation rehearsal | `NOT IMPLEMENTED` | Install from the tagged release on a second clean machine and record the result | Receiving team | `<UNASSIGNED>` |

Detail: [TestingAndValidation.md](TestingAndValidation.md).

## 12. Values T&TEC Must Confirm

These values are currently project placeholders. They are **not** T&TEC
engineering values. They must be confirmed, not inferred.

| ID | Value | Current placeholder | Accountable role | Owner |
| --- | --- | --- | --- | --- |
| NI-CF-01 | Demand semantics and unit | `PTL132 GENERATION TOTALS` used as a demand proxy, MW assumed | Control Engineering | `<UNASSIGNED>` |
| NI-CF-02 | Total Available (TA) definition and unit | Total available capacity, MW assumed | Control Engineering | `<UNASSIGNED>` |
| NI-CF-03 | Total Running Availability (TRA) definition and unit | Total running available capacity, MW assumed | Control Engineering | `<UNASSIGNED>` |
| NI-CF-04 | SCADA temperature semantics | Ambient temperature, degrees Celsius assumed; sensor location unknown | Control Engineering | `<UNASSIGNED>` |
| NI-CF-05 | Corrected System Spin definition | Imported tag used verbatim; never reconstructed | Control Engineering | `<UNASSIGNED>` |
| NI-CF-06 | OSI quality-code mapping | `Good`→`good`, `Questionable`→`uncertain`, `Other`→`unknown` | Control Engineering and OSI owner | `<UNASSIGNED>` |
| NI-CF-07 | Source timezone and interval semantics | `America/Port_of_Spain`; interval-summary rows; `Avg Value` | SCADA data owner | `<UNASSIGNED>` |
| NI-CF-08 | Data-freshness and stale-data limits | Configurable prototype limits | Control-room process owner | `<UNASSIGNED>` |
| NI-CF-09 | Required operating reserve | 30 MW project target | Control Engineering | `<UNASSIGNED>` |
| NI-CF-10 | Generation-need probability bands | Watch 0.20, Prepare 0.50, Add generation 0.80 | Control Engineering | `<UNASSIGNED>` |
| NI-CF-11 | Small generation block capacity | 15 MW, `UNCONFIRMED` | Generation Operations | `<UNASSIGNED>` |
| NI-CF-12 | Startable small block count | 3 configured; approximately 2 requested verbally | Generation Operations | `<UNASSIGNED>` |
| NI-CF-13 | Small block lead time | 20 minutes | Generation Operations | `<UNASSIGNED>` |
| NI-CF-14 | Heavy generation block capacity | Unconfigured; MW guidance suppressed | Generation Operations | `<UNASSIGNED>` |
| NI-CF-15 | Heavy block lead time | 60 minutes | Generation Operations | `<UNASSIGNED>` |
| NI-CF-16 | Startup, synchronization, and ramp times | Prototype configuration | Generation Operations | `<UNASSIGNED>` |
| NI-CF-17 | Weather sampling-point weights | 11 prototype points; Point Lisas 0.50, Mayaro 0.30, Scarborough 0.50 | Load forecasting owner | `<UNASSIGNED>` |
| NI-CF-18 | Approved forecast and prediction-interval limits | None; prototype metrics only | Model approver | `<UNASSIGNED>` |
| NI-CF-19 | Unit status, outage, derate, and maintenance inputs | Not represented in the planner | Generation Operations | `<UNASSIGNED>` |
| NI-CF-20 | Value and timestamp tolerances | 0.1 MW reconciliation check only | SCADA data owner | `<UNASSIGNED>` |

Detail: [SCADA_OSI_CONFIRMATION_REGISTER.md](SCADA_OSI_CONFIRMATION_REGISTER.md),
[DataDictionary.md](DataDictionary.md),
[KnownRisksAndOpenDecisions.md](KnownRisksAndOpenDecisions.md).

## 13. Frontend Gaps

| ID | Item | Status | Accountable role | Owner |
| --- | --- | --- | --- | --- |
| NI-FE-01 | Authentication in the user interface | `NOT IMPLEMENTED` | Cybersecurity and application team | `<UNASSIGNED>` |
| NI-FE-02 | End-to-end browser tests | `NOT IMPLEMENTED` | Application team | `<UNASSIGNED>` |
| NI-FE-03 | Accessibility audit | `NOT IMPLEMENTED` | Product and accessibility owners | `<UNASSIGNED>` |
| NI-FE-04 | Visual regression tests | `NOT IMPLEMENTED` | Application team | `<UNASSIGNED>` |
| NI-FE-05 | Map layer and wind animation unit tests | `NOT IMPLEMENTED` | Application team | `<UNASSIGNED>` |
| NI-FE-06 | Browser and viewport approval | `PROTOTYPE UNCONFIRMED` | Control-room process owner | `<UNASSIGNED>` |
| NI-FE-07 | External map tile and browser-side weather dependency | `PARTIAL` | Cybersecurity and platform | `<UNASSIGNED>` |

`Dashboard.tsx` is large and carries maintenance risk. Splitting it is
recommended work for the receiving team, not a release blocker.

## 14. Relationship To Other Registers

This register is a consolidated, owner-assignable view. It does not replace the
detailed registers.

| Register | Use it for |
| --- | --- |
| [KnownRisksAndOpenDecisions.md](KnownRisksAndOpenDecisions.md) | The full risk and decision identifiers (`KR`, `SD`, `ML`, `OP`, `WX`, `GO`, `SEC`, `REL`, `TST`) |
| [SCADA_OSI_CONFIRMATION_REGISTER.md](SCADA_OSI_CONFIRMATION_REGISTER.md) | Tag-level SCADA and OSI confirmations |
| [HandoverChecklist.md](HandoverChecklist.md) | The transfer and acceptance sign-off |
| [ReleaseRecord-v1.0-handover-rc1.md](ReleaseRecord-v1.0-handover-rc1.md) | What was validated at this release, and how |
| [TestingAndValidation.md](TestingAndValidation.md) | Test-by-test detail and acceptance criteria |

When this register and a detailed register disagree, the detailed register is
correct and this register must be corrected.

## 15. Closure Rule

This register is closed only when:

1. Every `<UNASSIGNED>` is replaced with a name, an organisation, and a date.
2. Every `NOT IMPLEMENTED` item has an accepted delivery phase or a recorded
   decision not to implement it.
3. The receiving team accepts the residual risk in
   [HandoverChecklist.md](HandoverChecklist.md) section 26.

Until then, WGDSS remains a read-only advisory prototype in the
`TECHNICALLY_VALIDATED_PROTOTYPE` state. It must not be presented as an
operationally approved system.
