# Payment API audit

Audited 22 December 2026 from the source of `backend/` and the PostgreSQL schema in
[backend/migrations](../../backend/migrations). Test results are at the end.

## Verdict

The payment core is financially consistent by construction, and the database enforces it a second time. No defect in
money handling was found. Every endpoint below is implemented with real business logic against PostgreSQL. No
endpoint returns mock data.

## Endpoints that produce payment workload

`Who`: a valid session token. `PIN`: the four-digit MPIN in the same request. `Key`: an `Idempotency-Key` header.

| Purpose | Endpoint | Who may call | Guard | One DB transaction | Idempotent | Tests |
|---|---|---|---|---|---|---|
| Register | `POST /v1/auth/register` | anyone, limited by address | password rules, Argon2id | yes | unique email; simultaneous sign-ups make one account | `test_accounts.py` |
| Sign in | `POST /v1/auth/login` | anyone, limited by account and address | password | yes | – | `test_accounts.py`, `test_limits.py` |
| Sign in with MPIN | `POST /v1/auth/login-pin` | a trusted browser | PIN | yes | – | `test_pins.py` |
| Set MPIN | `PUT /v1/auth/pin` | Who | password | yes | – | `test_pins.py` |
| Renew, sign out | `POST /v1/auth/refresh`, `/logout`, `/logout-everywhere` | Who | refresh-token rotation, reuse ends the session | yes | concurrent renewals: one wins | `test_sessions.py` |
| Check a token | `GET /v1/auth/validate`, `/.well-known/jwks.json` | Who / anyone | Ed25519 signature | – | – | `test_sessions.py` |
| Wallet balance | `GET /v1/wallet` | Who | own wallet only | read | – | `test_money.py` |
| Add sandbox money | `POST /v1/wallet/top-ups` | Who | daily limit, locked before it is read | yes | Key | `test_money.py` |
| Find a recipient | `GET /v1/recipients` | Who | rate-limited lookups | read | – | `test_money.py` |
| Read a QR code | `POST /v1/codes` | Who | strict code format; nothing is paid | read | – | `test_pins.py::test_codes` |
| Send money | `POST /v1/transfers` | Who | **PIN**, balance | yes, both wallets locked in id order | Key | `test_money.py`, `test_pins.py` |
| Receive money | personal number or code → transfer | Who | as above | yes | Key | `test_pins.py::test_money_arrives_by_number` |
| Shop payment request | `POST /v1/merchant/payments` | shop owner or API key | shop approved | yes | Key | `test_money.py` |
| Checkout / pay a request | `POST /v1/payments/{reference}/pay` | Who | **PIN**, exact amount shown, request open, not own shop | yes, payment row locked first | Key | `test_money.py`, `test_pins.py` |
| Pay at the counter (shop QR) | `POST /v1/shops/{pay_id}/payments` | Who | **PIN**, shop trading | yes | Key | `test_pins.py::test_paying_a_shop_at_the_counter` |
| Verify a payment | `GET /v1/payments/{reference}`, `GET /v1/merchant/payments/{reference}` | payer / shop | only parties see it | read | – | `test_money.py` |
| Transaction history, receipt | `GET /v1/transactions`, `GET /v1/transactions/{id}` | Who | own entries only; keyset pages | read | – | `test_money.py` |
| Refund | `POST /v1/merchant/payments/{reference}/refunds` | shop owner or API key | completed payment, never above what is left | yes, payment row locked | Key | `test_money.py`, `test_domain.py` |
| Cancel a request | `POST /v1/merchant/payments/{reference}/cancel` | shop | only while open | yes | – | `test_money.py` |
| Reconcile the ledger | `POST /v1/admin/reconciliations` | staff with permission | – | read | – | `test_staff.py` |

## Financial consistency: how it is enforced

| Rule | Application | Database |
|---|---|---|
| Money is whole paisa, never a float | `check_amount` refuses non-integers, booleans, ≤ 0 and > 1 crore ([money.py](../../backend/src/kavach_pay/domain/money.py)) | `bigint` columns |
| Every movement adds up to zero | `Posting.__post_init__` ([ledger.py](../../backend/src/kavach_pay/domain/ledger.py)) | deferred constraint trigger `entries_balanced`, at least two lines |
| No overdraft | `move()` checks the locked balance | `CHECK (balance >= 0 OR kind = 'funding')` |
| A balance changes only by an entry | the application has no `UPDATE` right on balances | trigger `apply_entry`, `balance_after` must match |
| History cannot be rewritten | – | entries, transactions and audit log refuse `UPDATE`, `DELETE`, `TRUNCATE` |
| One event moves money once | idempotency keys ([idempotency.py](../../backend/src/kavach_pay/application/idempotency.py)) | `UNIQUE (kind, reference_id)` on transactions |
| No deadlock between opposite transfers | accounts locked in id order | `pay.lock_accounts` sorts before `FOR UPDATE` |
| A payment is paid once | payment row locked before the state is read | trigger refuses leaving `completed` or `cancelled` |
| Refunds never exceed the payment | `check_refund` on the locked row | `CHECK (refunded BETWEEN 0 AND amount)`, `refunded` only grows |

Concurrency was considered explicitly. `refunded` is a column on the locked payment row and grows with
`refunded = refunded + $2`, so two simultaneous refunds read each other's result after the lock, and the CHECK
backs that up. Tests send such requests together (`test_simultaneous_transfers_cannot_overspend`,
`test_two_people_cannot_both_pay`, `test_refunds_together_never_exceed_the_payment`,
`test_the_same_key_pays_once_even_when_sent_together`, `test_paying_and_cancelling_together_has_one_winner`).

## MPIN

| Property | Value |
|---|---|
| Length | 4 digits; 1111, 1234, 4321 and 1212-style PINs are refused |
| Storage | Argon2id of a peppered value; never readable (`test_no_secret_is_stored_readable`) |
| Where it is asked | every transfer and payment, in the same request as recipient and amount; being signed in never approves money |
| Guessing | a try is counted **before** the slow hash, so parallel guesses share no count; 15-minute pause after 5 wrong, blocked after 10 until a new MPIN is set with the password |

## Measurement of every request

Every request passes one middleware ([middleware.py](../../backend/src/kavach_pay/presentation/middleware.py)):
an arrival counter (before load shedding), a duration on a monotonic clock, the status, a request id in the log, and
one raw observation for Kavach. Routes are named by template (`/v1/payments/{reference}`), so unknown paths cannot
create new metric series (`test_unknown_paths_and_methods_cannot_create_new_series`). Our counts equal Prometheus'
counts (`test_our_counts_equal_prometheus_counts`). Business outcomes (`payment ok`, `wrong_pin`, …) go to
`business_events_total`.

A single payment therefore appears within one controller cycle (5 s) as one arrival of
`POST /v1/payments/{reference}/pay` with its duration, and on the dashboard at its next refresh (5 s). It does not
create a spike or a scaling decision on its own. One request per five seconds is far below one pod's capacity.

## Findings

| # | Severity | Finding | Action |
|---|---|---|---|
| A1 | Low | Endpoints outside the experiment mix (registration, MPIN setup, code reading, counter payments, refunds, top-ups) have no measured cost. They count as 1 standard request each. | Measure them with `costs` before they become a large share of demand. Today they are 0.01% of training arrivals. |
| A2 | Info | Registration reveals whether an email is registered. Known and limited by address, see [system audit](system-audit.md). | None in a closed sandbox. |
| A3 | Info | The ledger check reads every entry and may take two minutes on large ledgers. | Already exempted from the 10 s limit (`test_only_the_whole_ledger_may_take_longer`). |
| A4 | **High** | Found in the browser check after the campaign: a new customer's wallet showed "This page did not load". The history query joined the wallet and then asked for its newest entries; PostgreSQL walked all 514,246 ledger entries backwards looking for a wallet that had none: 1.66 s alone, over the 5 s database limit under load. | **Fixed**: the wallet is found first, so only its own entries are read (index `entries_by_account`): 9.7 ms for that account, 17 ms for the busiest one, 0.4 ms with a generic plan ([queries.py](../../backend/src/kavach_pay/infrastructure/database/queries.py)). The scripted payers that read history in the experiments have about 2,000 entries each; for them the old plan stopped after 6,780 entries (27 ms), so the measured cost weights stand. |
| A5 | Low | Staff pages slow on a large ledger: the overview takes 0.58 s (it counts today's payments and transfers by reading both tables), a payment search for a shop name that matches nothing takes 1.15 s. | Not changed. Indexes would make every measured payment and transfer write more, which would change the costs and capacity already measured. Do it after the experiments. |

No unnecessary endpoint was found, and none was added. The timings in A4 and A5 were measured with `EXPLAIN ANALYZE`
on the cluster's database on 22 December, 02:00–02:10 UTC.

## Test results

Run on 22 December 2026 against PostgreSQL 17 (the Compose database on port 5433; every test database is created
and deleted by the tests):

| Suite | Command | Result |
|---|---|---|
| Backend | `ruff check .`, `ruff format --check .`, `pytest -q`, in the project's environment | clean, clean, **176 passed** in 230 s (01:47 UTC); again after the history fix A4: **176 passed** in 198 s |
| Website unit tests | `npm run check`, `npm test` | types clean, **27 passed** (02:56 UTC, last change) |

The money tests named above run requests at the same moment on purpose, so they check the locks, not only the logic.
The browser walk through sign-up, top-up, transfer with review and MPIN, refusal of an overdraft, shop payment and
refund is recorded in the [interface audit](UI_UX_AUDIT.md).
