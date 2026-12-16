import type { Tokens } from "@/types/payment";

export const ACCESS = "kavach_access";
export const REFRESH = "kavach_refresh";

/** httpOnly keeps both tokens out of reach of any script running in the page. */
export const DEVICE = "kavach_device";
export const shared = {
  httpOnly: true,
  sameSite: "lax",
  secure: process.env.NODE_ENV === "production",
  path: "/",
} as const;

export function tokenCookies(tokens: Tokens) {
  return [
    // Expires a little early, so a token is renewed before the services refuse it.
    { ...shared, name: ACCESS, value: tokens.access_token, maxAge: tokens.expires_in - 30 },
    { ...shared, name: REFRESH, value: tokens.refresh_token, maxAge: 30 * 24 * 60 * 60 },
  ];
}
