# 0005 — Argon2id, short access tokens, rotating refresh tokens

**Status:** accepted, 2026-12-15

**Decision.**
- Argon2id with 19 MiB, 2 iterations and 1 lane: OWASP's stated minimum.
- Access token: JWT signed with Ed25519, valid 10 minutes. Other services hold only the public key.
- Refresh token: 256 random bits, stored as a SHA-256 hash, single use. Presenting a used token revokes
  the session, because it means someone copied it.
- Logout revokes the session at once. `/v1/auth/validate` checks the session in the database; offline
  verification accepts an access token until it expires.

**Password length (added 2026-12-16).** At least 6 characters, at the request of the project owner, so that the sandbox
is easy to use. NIST SP 800-63B-4 asks for 15 when a password is the only factor, and the first version required that.
Limits on sign-in attempts, the list of common passwords and Argon2id remain, but six characters are weak against
somebody who has stolen the table. A service with real money must go back to 15 or add a second factor.

**Why not RFC 9106's 64 MiB setting?** Pods have 160 MiB. Two concurrent logins at 64 MiB would be most of
it. The lower setting is still OWASP-recommended, and it is identical for every scaling strategy.

**Alternatives.** Server-side sessions only (a database read on every request everywhere); long-lived JWTs
(cannot be withdrawn); HS256 (every verifier could also forge tokens).

**Consequence.** A stolen access token works for at most 10 minutes on services that verify offline. Money
movement in `core` will therefore check the session online.
