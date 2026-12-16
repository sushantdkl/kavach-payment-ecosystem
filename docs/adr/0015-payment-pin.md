# 0015 — A four-digit MPIN approves payments

**Status:** accepted, 2026-12-16.

**Decision.**
- The website signs each reviewed destination, amount, note, issue time and idempotency key using a session-bound
  HMAC. A review is valid for up to five minutes in the same access session.
- Sending money and paying a shop need a four-digit MPIN in the same request as the recipient and the amount, so one
  approval covers only that payment. Being signed in is never enough.
- Four digits have only 10,000 combinations, so a stolen table would be broken in minutes by hashing alone. The PIN is
  first mixed with a key that is not in the database (HMAC-SHA-256, `PIN_KEY`) and with the account, then hashed with
  Argon2id.
- Five wrong tries in a row cause a pause of 15 minutes after each further one, ten block the PIN. Only the password
  sets a new one. A try is counted before the slow hash, so guesses sent together cannot share one count.
- A PIN signs in only on a browser where the person chose that after a full sign-in. That browser holds a random
  token, of which the database keeps a hash, for 90 days. A PIN alone never opens an account elsewhere.
- Sequences, four equal digits and repeated pairs are refused.
- A recovery code, shown once and stored as a hash, replaces a forgotten password. There is no email in the sandbox.

**Alternatives.** The password for every payment (people would choose shorter ones); a code by SMS (needs a paid
provider and is easily redirected); passkeys (better, but they need HTTPS and a registered domain).

**Consequence.** Every payment costs one Argon2id hash more, so costs, weights and capacities measured on 2026-12-15 no
longer hold and are measured again. Losing `PIN_KEY` makes every PIN useless; people then set a new one.
