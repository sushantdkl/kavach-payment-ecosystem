# Architecture

Two systems that work independently. The payment platform must run normally with Kavach switched off, and
Kavach knows the platform only through telemetry and the Kubernetes scale interface.

```mermaid
flowchart TB
  subgraph P["Payment platform"]
    UI["Customer app · Merchant portal · Admin portal"] --> GW["Ingress"]
    GW --> AUTH["auth service"]
    GW --> CORE["core service<br/>accounts · wallet · payments · ledger · merchants"]
    AUTH --> DB[(PostgreSQL)]
    CORE --> DB
    DB --> OUT["outbox worker<br/>webhooks · notifications"]
  end
  P -- "metrics only" --> PROM["Prometheus + Kubernetes API"]
  subgraph K["Kavach AI"]
    PROM --> COL["Collector"] --> STORE[("Run store")]
    COL --> F["Forecaster"] --> D["Decision engine"]
    COL --> A["Burst rules + Isolation Forest"] --> D
    STORE --> R["Retraining job"] --> REG["Model registry"] --> F
  end
  D -- "replica count, ACTIVE mode only" --> K8S["Kubernetes"] --> P
```

## Deployable units

| Unit | Contents | Scales on | Phase |
|---|---|---|---|
| `auth` | Registration, login, sessions | Request rate; CPU-bound by password hashing | 1 |
| `core` | Accounts, wallet, payments, ledger, merchants, reporting | Request rate; partly database-bound | 4 |
| `worker` | Outbox delivery | Queue depth | 4 |
| `kavach` | Collector, controller | Fixed at one | 2, 9 |
| `postgres` | One instance, one database, a schema per module | Not autoscaled | 1 |
| `prometheus` | Short retention; runs are exported to files | Fixed | 2 |

This is fewer services than the concept drawing. The reasons are in
[ADR 0002](../adr/0002-modular-monolith.md).

## Rules between modules

- A module owns its schema. Other modules call its Python interface, never its tables.
- `core` verifies access tokens with the public key only. It cannot mint them.
- Money changes through one function, `ledger.post()`.
- Kavach has no database credentials for the platform.

## Control loop

Every 2 s: read metrics → reject if older than 6 s → forecast → add headroom → assess shape and anomaly →
apply emergency rules → apply rate limits, scale-down wait and bounds → check schedulable capacity → log
the decision and its reasons → write the scale, in ACTIVE mode only.

| Mode | Computes | Writes replicas | HPA |
|---|---|---|---|
| OFF | No | No | May run |
| SHADOW | Yes, logged | No | May run |
| ACTIVE | Yes, logged | Yes | Must be absent; the controller refuses to start otherwise |

## Resource budget on this laptop

Ryzen 5 5500U (6 cores, 12 threads), 15.3 GiB RAM, of which Docker can use about 7.4 GiB. At inspection
only 2.1 GiB of host memory was free.

| Part | CPU request | Memory |
|---|---:|---:|
| Kubernetes node itself | about 500m | about 1.2 GiB |
| PostgreSQL | 500m | 512 MiB |
| Prometheus | 200m | 512 MiB |
| Kavach | 200m | 384 MiB |
| `auth`, up to 8 pods | 8 × 250m | 8 × 160 MiB |
| `core`, up to 8 pods | 8 × 250m | 8 × 192 MiB |
| Load generator | 1000m | 512 MiB |

These are planning estimates, to be replaced by measurements in Phase 2. They total about 6.4 cores and
5.8 GiB, which fits only if the host is quiet. Grafana and tracing are therefore optional.
