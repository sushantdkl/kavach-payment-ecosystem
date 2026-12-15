import "server-only";

/** Only this server uses these addresses. They are never sent to a browser. */
export const config = {
  // In the cluster the two parts of the platform run, and grow, separately.
  authUrl: process.env.AUTH_URL ?? "http://127.0.0.1:8000",
  paymentsUrl: process.env.PAYMENTS_URL ?? process.env.AUTH_URL ?? "http://127.0.0.1:8000",
  // Empty: the pages about Kavach say that it is not connected. Everything else works.
  kavachUrl: process.env.KAVACH_URL ?? "",
  kavachToken: process.env.KAVACH_TOKEN ?? "",
  publicUrl: process.env.PUBLIC_URL ?? "http://localhost:3000",
};
