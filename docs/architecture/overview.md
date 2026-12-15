# Architecture

Two systems that work independently. The payment platform runs normally with Kavach switched off. Kavach knows the
platform only through request counts and durations, and through the Kubernetes scale interface.

```mermaid
flowchart LR
  B["Browser"] --> W["Website server<br/>Next.js"]
  subgraph P["Payment platform · backend"]
    A["backend-auth<br/>sign-in, sessions"]
    M["backend-payments<br/>wallet, payments, ledger"]
    H["backend-webhooks<br/>tells shops about payments"]
  end
  W --> A & M
  A & M & H --> D1[("kavach_pay_db")]
  subgraph K["Kavach AI · ai"]
    C["controller<br/>measure, forecast, decide"]
    T["trainer"]
    R["api, read and settings"]
  end
  W -- "staff only" --> R
  C -- "counts and durations, every 5 s" --> A & M
  C -- "number of pods" --> KU["Kubernetes"]
  KU --> A & M
  C & T & R --> D2[("kavach_ai_db")]
  PR["Prometheus"] --> G["Grafana"]
  PR -. "scrapes" .-> P
  C -. "memory, throttling" .-> PR
```

## Parts

| Folder | What it is | Runs as |
|---|---|---|
| `frontend` | Website for customers, shops, staff and Kavach. React and TypeScript on Next.js | 1 pod |
| `backend` | Payment platform in Python with FastAPI. One program, started in three roles | 1 to 8 pods per service |
| `ai` | Kavach in Python: controller, trainer, API | 1 pod each |
| `experiments` | Scripted customers and the recorded studies | a job, only when started |
| `infrastructure` | Kubernetes, Prometheus and Grafana files | – |

Why one program in two services: money must be booked in one transaction, so the code stays together, but
sign-ins and payments cost very different processor time and scale apart ([ADR 0002](../adr/0002-modular-monolith.md)).

## Layers inside `backend` and `ai`

`domain` (rules, pure Python) ← `application` (what the system can do, and the interfaces it needs) ←
`infrastructure` and `presentation` (databases, Kubernetes, HTTP) ← `bootstrap` (puts everything together).
An arrow points to what is known. A test reads all imports and fails if an inner layer knows an outer one.

## One round of Kavach, every five seconds

1. **Measure.** Read new observations from every pod, put them together, calculate demand and percentiles.
2. **Judge.** Compare with the baseline, name the shape, ask the anomaly detector.
3. **Check earlier forecasts** against what really happened.
4. **Forecast** demand for the time a new pod needs to start.
5. **Decide** with the formula and the safety rules.
6. **Act** in ACTIVE mode only, through the `scale` interface.
7. **Record** the decision with inputs and reasons, then watch whether the pods really became ready.

| Mode | Measures | Decides | Changes pods |
|---|---|---|---|
| OFF | yes | no | no |
| SHADOW | yes | yes, recorded | no |
| ACTIVE | yes | yes, recorded | yes; refuses while an HPA controls the same service |

If Kavach stops, the number of pods stays as it is and payments go on.

## Borders that protect people

| Border | How it is kept |
|---|---|
| Kavach cannot read customer data | another database and role, without the right to connect; a network rule keeps its API away from everything but the website |
| Kavach can only scale | its Kubernetes role may read pods and change `scale` of two named deployments |
| The browser never holds a readable token | tokens live in `httpOnly` cookies ([ADR 0013](../adr/0013-sessions-live-in-the-website-server.md)) |
| Measurements identify nobody | endpoint patterns, never addresses, accounts or bodies |

More: [APIs](api.md) · [databases](../database/README.md) · [algorithms](../algorithms/README.md) ·
[decisions](../adr/).
