# Proposed Production Infrastructure

## 1. Status

This is a proposal. Nothing here is built or approved.

It covers an internal single-site deployment inside T&TEC. It does not cover
public or multi-tenant hosting.

Application authentication is deliberately excluded at the owner's direction.
Section 4 sets out what that means for access control, because with no user
authentication the network boundary becomes the only thing restricting who can
reach the dashboard and the API.

## 2. What This System Actually Needs

Sizing should follow the real workload, not a generic template.

| Property | Measured or known value |
| --- | --- |
| Concurrent users | Control-room operators, single site. Tens at most |
| Request pattern | One dashboard snapshot poll every 5 seconds per open browser |
| Snapshot response time | 1.0 s median after optimisation |
| Database size | 295 MB SQLite today, dominated by SCADA raw measurements |
| Write pattern | Batch file ingestion, not continuous streaming |
| Model artifact | One 19.5 MB joblib file, loaded once at startup |
| Availability need | Advisory only. An outage delays information, it does not trip the grid |

This is a small workload. A single application host is appropriate. Container
orchestration, autoscaling, and multi-region design would add failure modes
without addressing any real requirement.

## 3. Proposed Topology

```mermaid
flowchart LR
    subgraph ControlRoom["Control-room network"]
        Browser["Operator browser"]
    end
    subgraph AppHost["Application host"]
        Nginx["nginx<br/>TLS, static frontend, reverse proxy"]
        Uvicorn["uvicorn<br/>FastAPI, 2 workers"]
        Nginx --> Uvicorn
    end
    subgraph DataHost["Database host"]
        PG[("PostgreSQL 16")]
        Backup["pg_dump + WAL archive"]
        PG --> Backup
    end
    subgraph Sources["Read-only sources"]
        Files["Approved SCADA file export drop"]
        Weather["Weather providers, outbound only"]
    end
    Browser -->|HTTPS| Nginx
    Uvicorn --> PG
    Files -.->|scheduled import| Uvicorn
    Uvicorn -.->|outbound HTTPS| Weather
```

The SCADA connection is a file drop, not a live interface. That remains true
until `KR-001` and `SD-011` are decided.

## 4. Access Control Without Authentication

With application authentication excluded, these become the only controls:

| Control | Requirement |
| --- | --- |
| Network reachability | The application host accepts inbound connections only from the control-room subnet. Enforced by host firewall and network ACL, not by the application |
| No public exposure | No route from the corporate WAN or internet to the application host |
| Outbound egress | Only the weather provider endpoints. Everything else denied |
| Database reachability | PostgreSQL accepts connections only from the application host |
| Attribution | None. Without authentication the system cannot record which operator viewed or evaluated a plan |

The attribution gap is worth stating plainly rather than discovering later. The
handover checklist has an operator acknowledgement item (`GO-007`) and an audit
ledger item (`GO-009`). Neither can be satisfied without some notion of user
identity. If those are later required, authentication returns as a dependency.

The capacity-plan endpoint accepts operator input and returns advice. Without
authentication, anyone who can reach the network can submit what-if plans. That
is acceptable only because the system cannot act on them.

## 5. Components

### 5.1 Application Host

| Item | Proposal | Reason |
| --- | --- | --- |
| Operating system | Ubuntu Server LTS, or Windows Server if that is the standard | Match what T&TEC already patches and supports |
| Python | Match the version in the current venv | Avoid an untested interpreter change at deployment |
| Process manager | `systemd` unit, or NSSM on Windows | Restart on failure, start on boot |
| ASGI server | `uvicorn`, 2 workers | Two gives headroom without multiplying memory for the model artifact |
| Reverse proxy | `nginx` | TLS termination, static frontend, request limits |
| Static frontend | `npm run build` output served by nginx | No Node runtime in production |

**Two workers is a constraint, not a free choice.** `CapacityPlanningService`
holds its plan context in process memory. With more than one worker, a plan
registered on worker A is invisible to worker B and the evaluate call returns a
spurious 404. `NEXT_TASKS.md` item 12 already records this. Either keep one
worker, or move that context to a shared store before scaling out. Two workers
with sticky sessions is not a safe workaround.

### 5.2 Database

| Item | Proposal |
| --- | --- |
| Engine | PostgreSQL 16 |
| Location | Separate host if one is available, otherwise same host with its own data volume |
| Connection | `psycopg2`, already in `requirements.txt` |
| Migration | `alembic upgrade head`, run as an explicit deployment step, never automatically at startup |
| Sizing | 50 GB to start. Current data is 295 MB; twelve months of five-tag SCADA at present resolution stays well inside this |

**Before any PostgreSQL cutover**, `TST-009` must be closed. The timezone
contract in `app/services/trinidad_time.py` was fixed and unit-tested against
simulated timezone-aware reads, but has never run against a real PostgreSQL
server. `DATABASE_AUTO_CREATE` must be `false` in production so schema changes
only ever happen through a reviewed migration.

### 5.3 Backup and Restore

| Item | Proposal |
| --- | --- |
| Nightly | `pg_dump` to a separate volume, 30 day retention |
| Continuous | WAL archiving if the recovery objective requires it |
| Model artifact | Version the joblib file alongside its release record. It is not in Git |
| Restore test | Quarterly restore to a scratch database, verifying migration head, row counts, and one dashboard value traced to source |

An untested backup is not a backup. `KR-005` stays open until a restore has
actually been performed.

### 5.4 Monitoring

Proportionate to an advisory system:

| Signal | Source | Alert when |
| --- | --- | --- |
| Service liveness | `GET /api/v1/health` | Non-200, or unreachable for 5 minutes |
| Component health | The same endpoint reports database, weather providers, grid provider | Any component reports `unhealthy` |
| Snapshot latency | nginx access log | Median above 3 s over 15 minutes |
| Data freshness | `scada_status` in the snapshot | Newest usable SCADA hour older than the agreed limit |
| Ingestion | Batch import watermark | No successful import within the expected window |
| Disk | Host metrics | Below 20 percent free |

Structured JSON logging already exists via `LOG_JSON`. Ship logs to whatever
T&TEC already runs rather than introducing a new stack.

The data-freshness alert matters more than uptime here. A dashboard that is up
but showing stale figures is more dangerous than one that is visibly down, and
the system already computes that staleness.

### 5.5 Secrets

No user authentication does not mean no secrets. The deployment still holds a
database password and optionally a WeatherAPI key.

| Item | Proposal |
| --- | --- |
| Storage | Environment file readable only by the service account, mode 0600 |
| Never in Git | `backend/.env` is currently tracked but empty. It should be removed from version control before production |
| Rotation | Document the procedure even if rotation is infrequent |

A secrets manager is disproportionate for two credentials on one host. If
T&TEC already runs one, use it.

### 5.6 Release Process

1. Tag a commit.
2. Build the frontend, run both test suites, run `alembic check`.
3. Back up the database.
4. Deploy code, run `alembic upgrade head`, restart the service.
5. Verify `/api/v1/health`, then trace one dashboard value to its source.
6. Roll back by redeploying the previous tag and restoring the backup if the
   migration was destructive.

Model releases are separate from code releases and follow the governance path,
not this one.

## 6. What This Proposal Does Not Solve

- `KR-001` and `SD-011`: no live SCADA or historian interface. This assumes a
  file drop.
- `GO-007` and `GO-009`: operator acknowledgement and an audit ledger are not
  achievable without user identity.
- `ML-019` and `ML-021`: no approved model artifact exists yet.
- The data limitation: roughly one month of SCADA history with unconfirmed
  quality-code semantics.

Deploying this infrastructure would give a well-run internal service. It would
not make the forecasts approved or the reserve policy confirmed.

## 7. Decisions Required

| # | Decision |
| --- | --- |
| 1 | Application host operating system, matching T&TEC's supported standard |
| 2 | Separate database host, or co-located |
| 3 | TLS certificate issuer for an internal hostname, or accept plain HTTP inside the control-room subnet |
| 4 | Recovery point and recovery time objectives, which determine whether WAL archiving is needed |
| 5 | Log and metric destination, reusing an existing platform if one exists |
| 6 | Whether the attribution gap in section 4 is acceptable, given `GO-007` and `GO-009` |
| 7 | Who owns the host, the database, and the release |
