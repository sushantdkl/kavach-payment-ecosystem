# The APIs

The running service describes itself with every field at `/docs` when started with `npm run dev`. This page
gives the overview.

## Payment API

Amounts are whole paisa. Every request that moves money needs an `Idempotency-Key` header: sending the same key
again returns the first answer and moves nothing. Errors have one form: `{"error": {"code", "message"}, "request_id"}`.

| For | Requests |
|---|---|
| Everybody | `POST /v1/auth/register`, `login`, `login-pin`, `recover`, `refresh`, `logout`, `logout-everywhere`, `password` · `PUT /v1/auth/pin` · `POST /v1/auth/recovery-code`, `devices`, `devices/forget` · `GET /v1/auth/validate`, `security`, `sessions` · `DELETE /v1/auth/sessions/{id}` · `GET /.well-known/jwks.json` |
| Customers | `GET /v1/wallet`, `/v1/transactions`, `/v1/transactions/{id}`, `/v1/recipients` · `POST /v1/wallet/top-ups`, `/v1/transfers` · `GET /v1/payments/{reference}` · `POST /v1/payments/{reference}/pay`, `/v1/shops/{pay_id}/payments`, `/v1/codes` |
| Shops | `POST`, `GET /v1/merchant` · `/v1/merchant/payments` with `cancel` and `refunds` · `/v1/merchant/report`, `keys`, `webhooks` |
| Staff | `/v1/admin/overview`, `report`, `customers`, `merchants`, `payments`, `audit`, `reconciliations` |

Enrolling a browser with `POST /v1/auth/devices` requires a session and the account password. Quick sign-in
uses a device token from an HttpOnly cookie and the MPIN. A trusted sign-in never authorises a payment.

Sending and paying need the MPIN in the request body ([ADR 0015](../adr/0015-payment-pin.md)). `/v1/codes` explains
what a scanned text means and refuses codes of real payment networks.

Shops can use an API key instead of signing in, for payments only.

The same program runs as two services, so that sign-ins and payments scale apart: `backend-auth` and
`backend-payments`.

**Port 9000, inside the cluster only:** `/livez`, `/readyz`, `/metrics` for Prometheus, and `/observations` for
Kavach. An observation holds a number, a time, a duration, the endpoint pattern and a status. It never holds an
address, an account or a request body.

## Kavach API

Only the website server may call it, with a service token. It first checks that the person is staff and has the
permission.

| Request | Answer |
|---|---|
| `GET /v1/services` | both services now |
| `GET /v1/services/{service}/telemetry`, `forecasts`, `decisions`, `scalings`, `models`, `trainings` | history |
| `GET /v1/runs`, `/v1/events` | experiments, and who changed what |
| `GET /v1/cluster-events` | Up to 100 recent backend workload events with timestamps, objects, types, reasons and counts. Returns 503 when unavailable. |
| `PATCH /v1/services/{service}` | mode, headroom, limits, or a fixed number of pods for a while |
| `POST /v1/services/{service}/trainings` | train now |
| `POST /v1/services/{service}/models/roll-back` | return to the model before |
