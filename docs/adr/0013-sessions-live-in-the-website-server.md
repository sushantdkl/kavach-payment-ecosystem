# 0013 — The browser never holds a token that a script can read

**Status:** accepted, 2026-12-15.

**Decision.** The Next.js server is the only client of the payment API. It keeps the access and the refresh token
in `httpOnly`, `SameSite=Lax` cookies and renews them before a page is rendered. Pages about Kavach follow the same
path: the server checks the person's permission, then calls Kavach with its own service token.

**Alternatives.** Tokens in `localStorage` can be read by any script that gets into the page. Calling the API
straight from the browser would need CORS and would publish the address of Kavach.

**Consequences.**

- Every page goes through the website server, so it has to be running for a person to pay.
- A refresh token works once. Requests that arrive together share one renewal in the memory of the server, so
  there is exactly one copy of the website. More copies would need a shared store.
- The payment service sees the website's address. The website passes on the address of the browser, and the
  service is told to trust it only in the cluster. A public deployment needs a proxy in front that overwrites
  this header, because otherwise a client could invent its address.
