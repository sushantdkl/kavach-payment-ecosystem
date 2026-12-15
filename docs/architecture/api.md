# The APIs

The running service describes itself with every field at `/docs` when started with `npm run dev`. This page
gives the overview.

## Payment API

Amounts are whole paisa. Every request that moves money needs an `Idempotency-Key` header: sending the same key
again returns the first answer and moves nothing. Errors have one form: `{"error": {"code", "message"}, "request_id"}`.

| For | Requests |
|---|---|
| Everybody | `POST /v1/auth/register`, `login`, `refresh`, `logout`, `logout-everywhere`, `password` · `GET /v1/auth/validate`, `sessions` · `DELETE /v1/auth/sessions/{id}` · `GET /.well-known/jwks.json` |
| Customers | `GET /v1/wallet`, `/v1/transactions`, `/v1/transactions/{id}`, `/v1/recipients` · `POST /v1/wallet/top-ups`, `/v1/transfers` · `GET /v1/payments/{reference}` · `POST /v1/payments/{reference}/pay` |
| Shops | `POST`, `GET /v1/merchant` · `/v1/merchant/payments` with `cancel` and `refunds` · `/v1/merchant/report`, `keys`, `webhooks` |
| Staff | `/v1/admin/overview`, `report`, `customers`, `merchants`, `payments`, `audit`, `reconciliations` |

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
| `PATCH /v1/services/{service}` | mode, headroom, limits, or a fixed number of pods for a while |
| `POST /v1/services/{service}/trainings` | train now |
| `POST /v1/services/{service}/models/roll-back` | return to the model before |
