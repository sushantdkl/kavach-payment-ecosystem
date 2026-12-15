# System audit

Inspected 15 December 2026 at commit `55abdfa`, before the restructuring. Status words: **Working** (seen
running), **Partial**, **Missing**.

| Component | Status | Evidence | Problem | Action |
|---|---|---|---|---|
| Accounts, login, sessions | Working | 68 tests on PostgreSQL 17.5; sign-up done in a browser | HTTP, rules and SQL sit in one flat package; routes call the store directly | Move into domain, application, infrastructure, presentation, bootstrap |
| Website sign-up, sign-in, sign-out pages | Working | Account created in the browser; tokens not readable by scripts; 12 parallel loads kept the session | Only the authentication part exists | Build the portals |
| Website tests | Missing | – | Flow was checked by hand only | Add automated workflow tests |
| Wallet, transfers, payments, refunds | Missing | No code | – | Build |
| Merchant and administration portals | Missing | Figma design only | – | Build |
| Ledger | Missing | ADR 0004 only | – | Build, with database constraints |
| Migrations | Working | Applied twice; second run changed nothing; edited file refused | One migration; application connects as the owner | Add financial schema; separate restricted role |
| Container image | Working | Builds; runs as user 10001 | Login service only | Rebuild for the new package |
| Kubernetes | Partial | Cluster `kavach-pay` exists and is empty; deployment was interrupted | Never run | Deploy and verify |
| Telemetry | Partial | Application metrics exposed and tested | No Prometheus, nothing collected | Deploy Prometheus and the collector |
| Machine learning, policies, controller | Missing | None in this repository. The prototype's is not reused: it was trained on simulated data | – | Build in `ai/` |
| Mock or placeholder data | None found | Pages show only values from the API | – | Keep it so |

## Findings to correct

1. **Clean Architecture is not followed.** `app.py` mixes HTTP, workflow and rules.
2. **The application could change its own history.** It connects as the database owner.
3. **All website users share one rate-limit address**, because the website server calls the API.
4. **Registration reveals whether an email is registered.** Hiding it needs email verification, which a
   closed sandbox does not have. Limited by address; recorded in the limitations.
5. **An attacker can lock a known account out of login for 15 minutes** by guessing. Accepted: the
   alternative is unlimited guessing.

## Security checks made

No credentials in git history (searched for the local database password and private keys). `.env`, keys and
kubeconfig are ignored. Frontend dependencies: `npm audit` reports none vulnerable.
