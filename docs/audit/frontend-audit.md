# Frontend audit, 16 December 2026

At the start of the handover, port 3030 led to Grafana. The payment and operations portals shared the website on port 8080. Inspection covered public and authenticated routes in Edge, the API callers and the in-progress MPIN implementation. The existing ledger, identity, reporting, merchant and controller services remain the authoritative systems.

| Surface | Finding | Implementation |
|---|---|---|
| Public | The product overview and photography competed with navigation and registration. | New landing page, registration and sign-in entry points, product sections and [image credits](../../frontend/src/app/%28public%29/credits/page.tsx). |
| Identity | New API capabilities needed visible enrolment, password proof for browser trust and recovery. | Registration confirms the MPIN and shows the recovery code once. Security supports password-confirmed setup, reset, trust and code replacement. The sandbox script leaves enrolment to the owner. |
| Wallet | Sending dominated. Receiving and camera use needed direct paths. | Balance controls, four shortcuts, personal QR generation, optional amount, upload, camera, manual entry and a polling incoming list. |
| Transfers and checkout | The browser could submit edited hidden fields after review. | Session-bound review signatures cover destination, amount, note, time and idempotency key. The API independently checks the MPIN and transaction. |
| Shops | A specific payment link and a reusable counter QR serve different needs. | Both are available for approved shops. Sales, payments, reports, credentials and refund controls remain in Business. |
| Staff | Management, ledger checks and operational work needed clear boundaries. | Administration links to management, audit and reconciliation. Permission checks gate operations and role changes. Sensitive actions use a confirmation dialog. |
| AI | Grafana duplicated monitoring. The custom view needed window context, endpoints and unavailable states. | Overview shows measured windows, tail latency, rates, pod counts, headroom and forecast status. Details add workload, replicas, outcomes and resource charts. Models shows training outcomes. Changes includes filtered Kubernetes event metadata. |
| Layout | Dense lists and forms had inconsistent navigation and feedback. | Shared [design tokens](../design/design-system.md), wrapping navigation, labels, notices, native dialogs and response states. |

## Infrastructure and data

The Grafana deployment, service, configuration and secret were removed after saving its local state under the ignored backup directory. Prometheus and the existing controller remain. pgAdmin was then optional via the Compose tools profile; it was removed on 22 December 2026 ([ADR 0010](../adr/0010-two-databases-in-docker.md)). No replacement monitoring service was added. The website polls the AI API. The event reader can list events in the namespace and omits raw Kubernetes messages.

Both PostgreSQL databases were backed up before recovery of Docker Desktop. Local verification used isolated PostgreSQL instances. Browser interactions there created sandbox transactions in the copies. Local measurement checks used the existing telemetry reader with localhost port mapping, window aggregation, statistics, persistence and API. The local processes had no Kubernetes pods or Prometheus readings. Their windows have zero ready pods and are excluded by the training query.

See [verification](functionality-verification.md), [accessibility](../design/accessibility-audit.md), [user flows](../design/user-flows.md), [UX decisions](../design/ux-laws.md) and [UI patterns](../design/ui-patterns.md).
