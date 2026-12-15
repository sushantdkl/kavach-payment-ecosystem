import "server-only";

const AUTH_URL = process.env.AUTH_URL ?? "http://127.0.0.1:8000";

export type Tokens = { access_token: string; refresh_token: string; expires_in: number };
export type Session = {
  account_id: string;
  email: string;
  full_name: string;
  session_id: string;
  session_expires_at: string;
};
export type Problem = { status: number; code: string; message: string; field?: string };
export type Result<T> = { ok: true; data: T } | { ok: false; problem: Problem };

const UNAVAILABLE: Problem = {
  status: 503,
  code: "unavailable",
  message: "We cannot reach the sign-in service. Try again shortly.",
};

/** Every call to the login service. It is made by this server, never by the browser. */
async function call<T>(method: string, path: string, options: { body?: object; token?: string } = {}) {
  const headers: Record<string, string> = {};
  if (options.body) headers["Content-Type"] = "application/json";
  if (options.token) headers.Authorization = `Bearer ${options.token}`;
  try {
    const reply = await fetch(`${AUTH_URL}/v1/auth/${path}`, {
      method,
      headers,
      body: options.body ? JSON.stringify(options.body) : undefined,
      cache: "no-store",
      signal: AbortSignal.timeout(12_000),
    });
    if (reply.ok) {
      const data = reply.status === 204 ? undefined : await reply.json();
      return { ok: true, data } as Result<T>;
    }
    const { error } = await reply.json();
    return { ok: false, problem: { ...error, status: reply.status } } as Result<T>;
  } catch {
    return { ok: false, problem: UNAVAILABLE } as Result<T>;
  }
}

export const register = (body: { email: string; full_name: string; password: string }) =>
  call<{ account_id: string }>("POST", "register", { body });
export const login = (body: { email: string; password: string }) =>
  call<Tokens>("POST", "login", { body });
export const validate = (token: string) => call<Session>("GET", "validate", { token });
export const logout = (token: string) => call<void>("POST", "logout", { token });
export const logoutEverywhere = (token: string) => call<void>("POST", "logout-everywhere", { token });

const renewals = new Map<string, Promise<Result<Tokens>>>();

/**
 * A refresh token works once, and using it twice ends the session. A browser can send several
 * requests with the same cookie at the same moment, so they share one renewal here.
 * The map lives in this process: running several web servers would need a shared store.
 */
export function renew(refreshToken: string): Promise<Result<Tokens>> {
  const current = renewals.get(refreshToken);
  if (current) return current;
  const started = call<Tokens>("POST", "refresh", { body: { refresh_token: refreshToken } });
  renewals.set(refreshToken, started);
  void started.then((result) => {
    // After a success, keep it briefly for requests that left with the old cookie.
    setTimeout(() => renewals.delete(refreshToken), result.ok ? 30_000 : 0).unref();
  });
  return started;
}
