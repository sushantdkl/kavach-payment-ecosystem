# What is done, what is left, and how to continue

Updated after every stage. If work stops, start here. Evidence for single items is in the
[verification checklist](audit/verification-checklist.md).

## Product refinement (started 2026-12-16)

| Stage | State | Where |
|---|---|---|
| Six-character passwords, clear message for mixed versions | Done, tested | `backend/src/kavach_pay/domain/accounts.py` |
| Grafana removed | Files removed; its replacement in Kavach AI is still to be built | old panels: `git show 9a147b2:infrastructure/grafana/platform.json` |
| MPIN, receiving numbers, QR codes, account recovery: backend | In progress | `backend/migrations/0005…`, `domain/pins.py`, `domain/codes.py`, `use_cases/pins.py` |
| Sign-in, registration, landing page | To do | `frontend/src/features/auth`, `frontend/src/app/(public)` |
| Wallet: send, receive, scan and pay, receipts | To do | `frontend/src/features/wallet`, `features/payments` |
| Merchant and administration pages | To do | `frontend/src/app/merchant`, `app/admin` |
| Kavach AI monitoring dashboard | To do | `ai/src/kavach_ai/presentation/api.py`, `frontend/src/features/kavach` |
| Responsive and accessibility checks | To do | `frontend/tests/browser` |
| Documents in `docs/design` and `docs/audit` | To do | |

## Research work that waits for the refinement

An MPIN check costs processor time, so payments cost more than when they were measured on 2026-12-15.
1. Deploy: `python scripts/cluster.py up`.
2. Repeat the measurements: costs per endpoint, then capacity, pod start and the comparison with Prometheus
   (commands in [the protocol](experiments/protocol.md)).
3. Collect training data with the laptop on mains power and otherwise unused, about 19 hours.
4. Training runs by itself. Then the studies: tuning about 6 hours, comparison about 35, components about 9.
5. Export the results, write them down with the negative ones, and fill in the last checklist items.
6. Restore the processor settings of Windows, see [limitations](limitations.md).
