# Ethics and security

## Action needed before collecting data

The submitted proposal described a *simulated* API and *generated* traffic. The revised
design stores accounts and runs real application operations. **Ask your supervisor whether the ethics
application needs amending, and record the answer in [`docs/ethics/`](../ethics/README.md).** No organic
user may be invited before that. Controlled tests with accounts created by the researcher involve no
participants.

## Boundaries

| Allowed | Not allowed |
|---|---|
| Accounts created for testing, sandbox balances | Real money, cards, bank details or identity documents |
| Load against our own isolated cluster | Load against any other address |
| Workload shapes described as request rates | Exploit code, evasion or attack tools |
| Public documentation from payment providers | Connecting to a live provider |

The platform must not be offered to the public. Operating a wallet in Nepal is a licensed activity under
Nepal Rastra Bank, and this project holds no licence. The interface says "Sandbox" wherever money appears.

## Data protection

If volunteers ever take part: informed consent, a withdrawal route, the minimum fields, no real names
required, and deletion after assessment. Telemetry never contains names, phone numbers, tokens or
passwords. Metric labels use route templates, never account IDs.

## Security design

| Risk | Control | Source |
|---|---|---|
| Stolen password table | Argon2id, at least 19 MiB, 2 iterations, 1 lane | OWASP; RFC 9106 |
| Weak passwords | Recommended: 15-character minimum for single-factor login, common-password blocklist, no composition rules. Built: 6, see ADR 0005 | NIST SP 800-63B-4 |
| Account discovery | Same message and the same hashing work for unknown accounts | OWASP |
| Stolen access token | 10-minute life; sessions can be revoked | RFC 8725 |
| Stolen refresh token | Stored only as a hash, rotated on use; reuse revokes the whole session | Common practice |
| Forged token | Fixed algorithm, checked issuer, audience and expiry | RFC 8725 |
| Password guessing | Per-account and per-address limits | NIST SP 800-63B-4 |
| Repeated payment | Idempotency key with request fingerprint | Stripe documentation |
| Taking another user's money | Ownership checked on the server for every account | OWASP |
| Forged webhook | Signature over timestamp and body | Stripe documentation |
| Altered history | No update or delete permission on ledger and audit tables | Ledger practice |
| Runaway scaling | Maximum replicas, rate limits, manual override | Ben David and Bremler-Barr (2021) |

The login rate limit conflicts with load testing. It is configuration with the **same value for every
strategy**, recorded in the run metadata. It is never disabled silently.

## Responsible reporting

Attack-like traffic is described by rate and failure ratio only. Negative results and invalid runs are
published. No claim of production readiness, regulatory compliance or attack protection is made. Use of AI
tools is recorded in the [AI-use log](../ethics/ai-use-log.md) so that it can be declared as the university
requires.
