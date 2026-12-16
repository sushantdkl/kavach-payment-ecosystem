# Security review

A review by the development tools and tests of this project, not by an independent expert. It covers a closed
sandbox on one computer. It is not a claim that the platform is ready for real money.

## What protects what

| Risk | Control | Checked by |
|---|---|---|
| Stolen password table | Argon2id, 19 MiB, 2 iterations | `test_password_is_stored_only_as_argon2id_at_the_owasp_setting` |
| Weak passwords | **Weaker than recommended:** 6 characters instead of 15 ([ADR 0005](../adr/0005-authentication.md)); list of common passwords, limited attempts | `test_weak_passwords_are_refused_without_being_repeated` |
| Guessing | Limits per account and address, shared by all pods | `test_limits.py` |
| Guessing or stealing the MPIN | Keyed hash, 5 tries then pauses, 10 then blocked; approves one payment only ([ADR 0015](../adr/0015-payment-pin.md)) | `backend/tests`, files on pins |
| Finding out who has an account at sign-in | Same answer and same work | `test_unknown_email_and_wrong_password_look_the_same` |
| Stolen session | Renewal tokens used once, stored as a hash; reuse ends the session | `test_sessions.py` |
| Forged token | Ed25519 with fixed algorithm, issuer, audience and expiry | `test_forged_tokens_are_refused` |
| Scripts in the browser reading tokens | `httpOnly` cookies | browser tests |
| Seeing or moving somebody else's money | Ownership checked on the server | `test_a_stranger_cannot_see_a_transaction`, `test_another_shop_cannot_touch_a_payment` |
| Too much power for staff | Four roles; a merchant is approved by another person | `test_each_role_can_do_only_its_work`, `test_merchant_is_approved_by_someone_else` |
| Paying twice | A key for every money request, also when sent at the same moment | `test_the_same_key_pays_once_even_when_sent_together` |
| Spending more than there is | Row locks and a database rule | `test_simultaneous_transfers_cannot_overspend` |
| Changed history | The application role cannot update or delete ledger and audit rows; reconciliation finds changes | `test_reconciliation_agrees_and_then_finds_tampering` |
| Webhooks used to reach inside | Private addresses refused | `test_webhooks_cannot_reach_inside` |
| Secrets in logs or metrics | Patterns instead of addresses; no bodies | `test_logs_hold_a_request_id_and_no_secrets` |
| Kavach reading customers | Another database and role without the right to connect | checked by hand on the cluster |
| Kavach changing more than pods | Role with `get, patch` on `scale` of two named deployments | [40-ai.yaml](../../infrastructure/kubernetes/40-ai.yaml) |
| Others calling Kavach's API | Token and a network rule | `test_only_the_website_may_call` |
| A harmful model file | No pickle, unexpected types refused, SHA-256 compared | `test_other_feature_schemas_and_changed_files_are_refused` |
| Breaking out of a container | Ordinary user, no extra rights, read-only file system | Kubernetes files |

## Secrets

Keys and passwords are made on the computer that runs the platform and are never in git: `.env`, `data/sandbox-accounts.json`
and `kubeconfig-local` are ignored, and Kubernetes holds the rest as secrets.

## Accepted weaknesses

See [limitations](../limitations.md#of-the-payment-platform). The most important: registration reveals whether an email
is known, a guesser can lock an account for 15 minutes, there is no encryption between pods, and
`localhost` uses HTTP.

## Before anything public

HTTPS, a proxy that overwrites the client address, email verification, a second factor for staff,
encrypted backups elsewhere, an independent test, and a licence from Nepal Rastra Bank. This project stops before that.
