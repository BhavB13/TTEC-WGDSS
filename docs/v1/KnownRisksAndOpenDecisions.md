# Known Risks and Open Decisions

## 1. Use

This register lists unresolved items.

Do not replace unknown values with assumptions.

Every table below carries an owner column. `<UNASSIGNED>` means no person has
accepted the item. Replace it with a name, an organisation, and a date.

The consolidated, owner-assignable view of everything that is NOT IMPLEMENTED
is [NotImplementedRegister.md](NotImplementedRegister.md). This register holds
the detailed identifiers; that register holds the delivery ownership. When the
two disagree, this register is correct.

Defects found by source-code review, and the changes applied for them, are
recorded in [CodeReviewFindingsAndFixes.md](CodeReviewFindingsAndFixes.md).
Items `KR-009`, `SD-031`, `ML-019`, and `ML-020` were referred here from that
review.

## 2. Production Blockers

| ID | Item | Current state | Required decision | Proposed owner |
| --- | --- | --- | --- | --- |
| KR-001 | Live SCADA interface | Not implemented | Approve read-only interface and network boundary | OT and OSI engineering |
| KR-002 | Authentication | Not implemented | Select identity provider and roles | Cybersecurity |
| KR-003 | TLS | Not implemented | Approve DNS, certificate, and proxy design | Platform and cybersecurity |
| KR-004 | PostgreSQL | Not deployment-verified | Build and test production database | Database team |
| KR-005 | Backup and restore | Not implemented | Set RPO and RTO and test restore | Database and platform teams |
| KR-006 | Central monitoring | Not implemented | Select logs, metrics, alerts, and retention | Site reliability team |
| KR-007 | Production packaging | Not implemented | Select service and deployment platform | Platform team |
| KR-008 | Upload security | File type and size only | Add identity, authorization, scanning, and retention | Cybersecurity |
| KR-009 | Timezone semantics under PostgreSQL | RESOLVED 2026-08-03. All bucketing normalises to naive Trinidad local before truncating, via `app/services/trinidad_time.py`. No migration was needed. PostgreSQL integration testing is still outstanding under `TST-009` | Database team and SCADA data owner |
| KR-010 | Unbounded weather query | RESOLVED 2026-08-04. `DemoReplayService._scada_overlay` now constrains weather reads to the source replay month before materialization. A regression test checks the SQL boundary. | Retain query-boundary tests as the database grows | Application team |
| KR-011 | Cold snapshot latency | MITIGATED 2026-08-04. A clean Python 3.12 runtime measured 19.25 s cold and 2.80 s warm after the bounded query fix. The frontend timeout is now 45 s. The original dashboard target and production service level are still unapproved. | Profile remaining cold work, warm the snapshot when approved, and define a response-time target | Service owner |

## 3. SCADA and OSI Decisions

| ID | Item | Current treatment | Confirmation required | Owner |
| --- | --- | --- | --- | --- |
| SD-001 | `PTL132 GENERATION TOTALS` | Demand proxy | Semantic owner and unit | `<UNASSIGNED>` |
| SD-002 | SCADA temperature | Ambient temperature | Sensor location, unit, and aggregation | `<UNASSIGNED>` |
| SD-003 | Corrected System Spin | Separate imported context | Official definition and unit | `<UNASSIGNED>` |
| SD-004 | TA | Available capacity context | Official definition and unit | `<UNASSIGNED>` |
| SD-005 | TRA | Running available capacity context | Official definition and unit | `<UNASSIGNED>` |
| SD-006 | `Good` | Strict accepted quality | OSI quality mapping | `<UNASSIGNED>` |
| SD-007 | `Other` | Conditional or unknown | OSI quality mapping | `<UNASSIGNED>` |
| SD-008 | Source timezone | America/Port_of_Spain | Export and historian behavior | `<UNASSIGNED>` |
| SD-009 | Interval average | Use `Avg Value` | Export aggregation semantics | `<UNASSIGNED>` |
| SD-010 | Late revisions | Preserve import evidence | Approved revision policy | `<UNASSIGNED>` |
| SD-011 | Live interface type | No option selected | Select PI Web API, approved PI SQL, OPC UA, REST API, database view, message queue, or approved file export | `<UNASSIGNED>` |
| SD-012 | PI or AVEVA product | No version assumed | Confirm product, version, support status, and owner | `<UNASSIGNED>` |
| SD-013 | Asset Framework mapping | Not implemented | Confirm database, element paths, attributes, and data references | `<UNASSIGNED>` |
| SD-014 | Recorded, interpolated, and summary use | Current files use interval summaries | Approve retrieval mode for each WGDSS field | `<UNASSIGNED>` |
| SD-015 | Digital states | No approved mapping | Supply unit-status points and state meanings | `<UNASSIGNED>` |
| SD-016 | Authentication | Blank disabled configuration | Approve service identity and authentication method | `<UNASSIGNED>` |
| SD-017 | Certificates | No production certificate | Approve issuer, trust store, renewal, and failure process | `<UNASSIGNED>` |
| SD-018 | Firewall path | No production route | Approve source, destination, port, protocol, direction, and network zones | `<UNASSIGNED>` |
| SD-019 | Query limits | Not defined | Approve page size, range, rate, concurrency, and timeout | `<UNASSIGNED>` |
| SD-020 | Stale-data limit | Prototype setting only | Approve per-field and provider stale limits | `<UNASSIGNED>` |
| SD-021 | Retry and circuit breaker | Design requirement only | Approve bounded retry and recovery policy | `<UNASSIGNED>` |
| SD-022 | Offline fallback | File path exists; policy not approved | Approve fallback source and dashboard label | `<UNASSIGNED>` |
| SD-023 | Backfill behavior | Rebuild supported for file workflows | Approve live revision and issued-forecast policy | `<UNASSIGNED>` |
| SD-024 | Audit retention | Not defined | Approve events, destination, retention, and access | `<UNASSIGNED>` |
| SD-025 | Monitoring | No central telemetry | Approve health, age, lag, quality, and failure alerts | `<UNASSIGNED>` |
| SD-026 | Source record identity | Hash used for files | Confirm live event identifier and revision identity | `<UNASSIGNED>` |
| SD-027 | Unit status tags | Not supplied | Confirm source tags, state sets, owners, and use | `<UNASSIGNED>` |
| SD-028 | Sampling frequency | Irregular export intervals retained | Confirm native scan, compression, and summary intervals | `<UNASSIGNED>` |
| SD-029 | Generator capacities | Prototype configuration | Supply approved capacities and derates | `<UNASSIGNED>` |
| SD-030 | Generator startup times | Prototype configuration | Supply approved start, synchronization, and ramp times | `<UNASSIGNED>` |
| SD-031 | Raw record identity | `stable_record_hash` includes `min_time` and `max_time` | Confirm whether interval extreme timestamps form part of a record's identity across re-exports | `<UNASSIGNED>` |

## 4. Forecast Decisions

| ID | Item | Current state | Decision | Owner |
| --- | --- | --- | --- | --- |
| ML-001 | Training history | Short historical archive | Obtain 12 months or more of approved data | `<UNASSIGNED>` |
| ML-002 | Target semantics | Demand proxy | Confirm target definition | `<UNASSIGNED>` |
| ML-003 | Model approval gate | Baseline improvement | Approve minimum improvement and stability | `<UNASSIGNED>` |
| ML-004 | Retraining | Supervised scripts | Approve schedule and authority | `<UNASSIGNED>` |
| ML-005 | Drift | No production monitor | Define drift thresholds | `<UNASSIGNED>` |
| ML-006 | Model registry | Local joblib artifact | Select approved registry or artifact store | `<UNASSIGNED>` |
| ML-007 | Backend dependency lock | Not present | Select lock and patch process | `<UNASSIGNED>` |
| ML-008 | Archived forecast weather | Past-only fallback can be used | Approve replay-weather evidence rules | `<UNASSIGNED>` |
| ML-009 | Dataset version | Source hashes only | Add one approved dataset release identifier | `<UNASSIGNED>` |
| ML-010 | Code version in artifact | Not stored | Add source-control commit to release manifest | `<UNASSIGNED>` |
| ML-011 | Dependency versions in artifact | Not stored | Add exact training and runtime environment manifest | `<UNASSIGNED>` |
| ML-012 | WAPE | Not calculated | Add metric with zero-denominator safeguard | `<UNASSIGNED>` |
| ML-013 | Error by hour | Not calculated as a release slice | Add and approve acceptance limits | `<UNASSIGNED>` |
| ML-014 | Error by temperature band | Not calculated as a release slice | Add and approve acceptance limits | `<UNASSIGNED>` |
| ML-015 | Prediction interval acceptance | Coverage is calculated | Approve target coverage and tolerance | `<UNASSIGNED>` |
| ML-016 | Formal model approval | Not implemented | Define reviewers, approvers, and release evidence | `<UNASSIGNED>` |
| ML-017 | Model hash enforcement | The reviewed local prototype is pinned to SHA-256 `52c5c7363837a9d4d6c030c71319650a3480c448f9e29bf2c062e5873507bacf`; the setting remains deployment-specific | Require a reviewed pin in every deployed environment and verify it after transfer | `<UNASSIGNED>` |
| ML-018 | Training recency weighting | 14-day half-life code constant | Review and approve or configure | `<UNASSIGNED>` |
| ML-019 | Frozen artifact predates feature-availability gating | Resolved for the current prototype. Schema v3 was built from corrected features and supports reproducible baseline-active horizons. The artifact is `TECHNICALLY_VALIDATED_PROTOTYPE`, not operationally approved | Preserve the reviewed hash and evidence; complete formal approval under `ML-016` | `<UNASSIGNED>` |
| ML-020 | Weather observation availability | `Weather` has no availability field; backfill sets `created_at` to the observation time | Add an availability field and obtain a supplier statement on observation latency | `<UNASSIGNED>` |
| ML-021 | Release baseline comparison | Resolved for the current prototype. The gate compares candidates with the strongest chronological-holdout baseline and activates `seasonal_naive_weekly` at +3h through +6h | T&TEC must still approve the gate, split policy, acceptance margin, and independent final test period | `<UNASSIGNED>` |

## 5. Risk and Operations Decisions

| ID | Item | Current value | Status | Owner |
| --- | --- | --- | --- | --- |
| OP-001 | Required reserve | 30 MW | Prototype unconfirmed | `<UNASSIGNED>` |
| OP-002 | Watch threshold | 0.20 | Prototype unconfirmed | `<UNASSIGNED>` |
| OP-003 | Prepare threshold | 0.50 | Prototype unconfirmed | `<UNASSIGNED>` |
| OP-004 | Add-generation threshold | 0.80 | Prototype unconfirmed | `<UNASSIGNED>` |
| OP-005 | Small block | 15 MW | Unconfirmed | `<UNASSIGNED>` |
| OP-006 | Startable small blocks | 3 | Requires approval | `<UNASSIGNED>` |
| OP-007 | Small-block lead time | 20 minutes | Requires approval | `<UNASSIGNED>` |
| OP-008 | Heavy block capacity | Unconfigured | Required before MW advice | `<UNASSIGNED>` |
| OP-009 | Heavy-block lead time | 60 minutes | Requires approval | `<UNASSIGNED>` |
| OP-010 | Shutdown planning | Not implemented | Define full shutdown policy | `<UNASSIGNED>` |
| OP-011 | Requested small-set count | Approximately 2 | Conflicts with current default of 3; confirm roster | `<UNASSIGNED>` |
| OP-012 | Unit status | Not represented in capacity planner | Supply approved status tags and eligibility rules | `<UNASSIGNED>` |
| OP-013 | Maintenance restrictions | Not represented | Supply outage, derate, and maintenance rules | `<UNASSIGNED>` |
| OP-014 | Continuous risk calibration | Normal residual approximation | Validate Brier score, calibration, and horizon behavior | `<UNASSIGNED>` |
| OP-015 | Unavailable numeric probability | Compatibility path can return 0 with `UNAVAILABLE` | Approve nullable or explicitly unavailable API design | `<UNASSIGNED>` |
| OP-016 | Reason-code registry | Driver categories only | Define stable reason identifiers and ownership | `<UNASSIGNED>` |

## 6. Weather Decisions

| ID | Item | Current state | Decision | Owner |
| --- | --- | --- | --- | --- |
| WX-001 | Weighted points | 11 prototype points | Approve geographic coverage | `<UNASSIGNED>` |
| WX-002 | Demand weights | Prototype exposure weights | Replace with approved load-zone factors | `<UNASSIGNED>` |
| WX-003 | Point Lisas weight | 0.50 | Confirm industrial treatment | `<UNASSIGNED>` |
| WX-004 | Mayaro weight | 0.30 | Confirm demand exposure | `<UNASSIGNED>` |
| WX-005 | Scarborough weight | 0.50 | Confirm Tobago treatment | `<UNASSIGNED>` |
| WX-006 | External data terms | Development use | Confirm production licensing | `<UNASSIGNED>` |
| WX-007 | Provider service level | Public services | Define outage and fallback policy | `<UNASSIGNED>` |

## 7. Frontend Risks

- No authentication.
- No end-to-end browser tests.
- No accessibility audit.
- No visual regression tests.
- Map tiles depend on external services.
- Browser wind flow calls Open-Meteo directly.
- Large `Dashboard.tsx` increases maintenance risk.
- Some legacy components and mock data remain in the repository.

## 8. Data Risks

- Local databases and model artifacts are not tracked.
- Root and backend SQLite files can be confused.
- Relative database paths depend on the working directory.
- Experiment sessions can contain sensitive source data.
- No formal retention process exists.
- No production data classification exists.

## 9. Documentation Risks

- Legacy documents remain in `docs/`.
- Some legacy files contain outdated thresholds or architecture.
- Some placeholders are empty.
- The older SCADA context assumes an XGBoost ensemble that the code does not
  contain.

Use [DocumentationAuditReport.md](DocumentationAuditReport.md).

## 10. Grid Operations Decisions

| ID | Item | Current state | Required decision | Proposed owner |
| --- | --- | --- | --- | --- |
| GO-001 | Approved unit roster | Mock rows only | Supply unit identifiers, capacities, tags, and owners | Generation Operations |
| GO-002 | Unit running state | Mock text only | Approve digital states, quality, and timestamp rules | Control Engineering and OSI owner |
| GO-003 | Unit availability | Aggregate TA exists; approved unit values do not | Approve unit availability source and derate treatment | Generation Operations |
| GO-004 | Planned outages | Not implemented | Approve source, schema, workflow, and owner | Generation Operations |
| GO-005 | Forced outages | Not implemented | Approve event source, states, and audit rule | Generation Operations |
| GO-006 | Maintenance restrictions | Not implemented | Approve derates, prohibited starts, and effective-time rules | Maintenance and Generation Operations |
| GO-007 | Operator acknowledgement | Not implemented | Approve identity, event, and retention | Control-room process owner |
| GO-008 | Operator override | Not implemented | Approve authority, reasons, duration, and review | Control Engineering |
| GO-009 | Operator audit ledger | Import and model evidence only | Define one linked decision ledger | Data governance |
| GO-010 | Stable reason codes | Driver categories and text | Approve controlled reason-code register | Control Engineering |
| GO-011 | Unit commitment | Not implemented | Define whether WGDSS will support this advisory function | Product owner |
| GO-012 | Dispatch planning | Not implemented | Define limits, costs, network constraints, and owner | Generation Operations |
| GO-013 | Post-event review | Replay evidence exists; workflow does not | Approve review process and retention | Control Engineering |

## 11. Security and Release Decisions

| ID | Item | Current state | Required decision | Proposed owner |
| --- | --- | --- | --- | --- |
| SEC-001 | Identity provider | None | Select approved identity provider | Cybersecurity |
| SEC-002 | Roles | No backend authorization | Approve roles and permissions | Cybersecurity and product owner |
| SEC-003 | Service accounts | None defined | Assign separate least-privilege identities | Platform and OT owners |
| SEC-004 | Secrets manager | Local environment files | Select approved secrets system | Platform security |
| SEC-005 | TLS and certificates | Not configured | Approve issuer, proxy, trust, renewal, and monitoring | Cybersecurity |
| SEC-006 | Network segmentation | No production design | Approve application, database, monitoring, and OT zones | OT security |
| SEC-007 | Upload security | Suffix and byte limit only | Add identity, scanning, decompression limits, and retention | Cybersecurity |
| SEC-008 | Central audit logging | Request logs only | Select log platform, retention, redaction, and access | Security Operations |
| SEC-009 | Vulnerability gate | Partially implemented. CI runs Ruff, `pip-audit`, and `npm audit`; no full static, dynamic, host, or artifact scan exists | Approve the complete security scanning toolchain and failure policy | Cybersecurity |
| SEC-010 | Dataset classification | Not defined | Classify SCADA, weather, model, and experiment data | Data governance |
| SEC-011 | Production PostgreSQL | Not tested in CI | Select service, hardening, backup, and owner | Database team |
| SEC-012 | Backend dependency lock | Not present | Select reproducible lock and patch process | Application and platform teams |
| REL-001 | Production platform | Not selected | Select service runtime and static frontend host | Platform team |
| REL-002 | Staging environment | Not present | Build production-like acceptance environment | Platform team |
| REL-003 | Release approval | No formal workflow | Assign application, database, model, security, and operator approvers | Change authority |
| REL-004 | RPO and RTO | Not defined | Approve recovery targets | Service and database owners |
| REL-005 | Production rollback | Documented only | Test application, model, and database rollback | Release owner |
| REL-006 | Runtime artifacts in handover | A transient SQLite journal appeared during the audit | Inspect, classify, and exclude or preserve runtime artifacts through an approved evidence path | Repository owner |

## 12. Testing and Acceptance Decisions

| ID | Item | Current state | Required decision | Proposed owner |
| --- | --- | --- | --- | --- |
| TST-001 | Forecast limits | Metrics exist | Approve limits by horizon and regime | Model approver |
| TST-002 | Risk calibration | Calibration support exists | Approve Brier and calibration limits | Model risk |
| TST-003 | Timestamp tolerance | Reconciliation uses 0.1 MW value check | Approve time and value tolerances | SCADA data owner |
| TST-004 | Performance targets | No load suite | Approve response, users, and data-volume targets | Service owner |
| TST-005 | Browser and viewport | Manual design target | Approve browsers and resolutions | Control-room process owner |
| TST-006 | Accessibility | No audit | Select standard and acceptance owner | Product and accessibility owners |
| TST-007 | UAT | Not executed | Define scenarios, users, and sign-off | Control-room UAT owner |
| TST-008 | Operational acceptance | Not executed | Define evidence and sign-off | Operational authority |
| TST-009 | PostgreSQL integration | Not in CI | Add production-engine tests | Database and test owners |
| TST-010 | OSI contract testing | Fail-closed provider only | Approve non-production OSI test environment | OT and OSI owner |

## 13. Decision Record Template

For each decision, record:

- Identifier.
- Date.
- Decision.
- Reason.
- Owner.
- Approver.
- Evidence.
- Affected files.
- Effective release.
- Review date.
