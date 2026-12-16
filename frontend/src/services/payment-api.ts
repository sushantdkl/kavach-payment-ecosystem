import "server-only";
import { cookies, headers } from "next/headers";
import { redirect } from "next/navigation";
import { config } from "@/config/server";
import { ACCESS } from "@/lib/cookies";
import type { Session, Tokens } from "@/types/payment";

export type Problem = { status: number; code: string; message: string; field?: string };
export type Result<T> = { ok: true; data: T } | { ok: false; problem: Problem };

const UNAVAILABLE: Problem = {
  status: 503,
  code: "unavailable",
  message: "We cannot reach the payment service. Try again shortly.",
};

type Options = {
  method?: "GET" | "POST" | "PUT" | "DELETE";
  body?: object;
  token?: string;
  /** Sent with everything that moves money: the same key can never move it twice. */
  key?: string;
  address?: string;
  agent?: string;
  /** For the few requests that may take longer than usual. */
  seconds?: number;
};

/** Every call to the payment platform. It is made by this server, never by the browser. */
export async function request<T>(path: string, options: Options = {}): Promise<Result<T>> {
  const sent: Record<string, string> = {};
  if (options.body) sent["Content-Type"] = "application/json";
  if (options.token) sent.Authorization = `Bearer ${options.token}`;
  if (options.key) sent["Idempotency-Key"] = options.key;
  if (options.address) sent["X-Forwarded-For"] = options.address;
  if (options.agent) sent["User-Agent"] = options.agent; // shown in the list of signed-in devices
  const base = path.startsWith("/v1/auth/") ? config.authUrl : config.paymentsUrl;
  try {
    const reply = await fetch(base + path, {
      method: options.method ?? (options.body ? "POST" : "GET"),
      headers: sent,
      body: options.body ? JSON.stringify(options.body) : undefined,
      cache: "no-store",
      signal: AbortSignal.timeout(1000 * (options.seconds ?? 12)),
    });
    if (reply.ok) return { ok: true, data: (reply.status === 204 ? undefined : await reply.json()) as T };
    const { error } = await reply.json();
    return { ok: false, problem: { ...error, status: reply.status } };
  } catch {
    return { ok: false, problem: UNAVAILABLE };
  }
}

/** The address of the browser, so that limits count people and not this server. */
export async function address() {
  return (await headers()).get("x-forwarded-for")?.split(",").at(-1)?.trim();
}

/** As the signed-in person. A session that has ended leads to the sign-in page. */
export async function call<T>(path: string, options: Omit<Options, "token" | "address"> = {}): Promise<Result<T>> {
  const token = (await cookies()).get(ACCESS)?.value;
  const result = await request<T>(path, { ...options, token, address: await address() });
  if (!result.ok && result.problem.status === 401) redirect("/sign-in?ended=1");
  return result;
}

/** For pages: the data, or the nearest error page. */
export async function load<T>(path: string): Promise<T> {
  const result = await call<T>(path);
  if (result.ok) return result.data;
  throw new Error(result.problem.message);
}

export const register = async (body: { email: string; full_name: string; password: string; pin: string }) =>
  request<{ account_id: string; recovery_code: string }>("/v1/auth/register", { body, address: await address() });
export const login = async (body: { email: string; password: string }) =>
  request<Tokens>("/v1/auth/login", {
    body,
    address: await address(),
    agent: (await headers()).get("user-agent") ?? undefined,
  });
export const validate = (token: string) => request<Session>("/v1/auth/validate", { token });
export const logout = (token: string) => request<void>("/v1/auth/logout", { method: "POST", token });
export const logoutEverywhere = (token: string) =>
  request<void>("/v1/auth/logout-everywhere", { method: "POST", token });

const renewals = new Map<string, Promise<Result<Tokens>>>();

/**
 * A refresh token works once, and using it twice ends the session. A browser can send several
 * requests with the same cookie at the same moment, so they share one renewal here.
 * The map lives in this process: running several web servers would need a shared store.
 */
export function renew(refreshToken: string): Promise<Result<Tokens>> {
  const current = renewals.get(refreshToken);
  if (current) return current;
  const started = request<Tokens>("/v1/auth/refresh", { body: { refresh_token: refreshToken } });
  renewals.set(refreshToken, started);
  void started.then((result) => {
    // After a success, keep it briefly for requests that left with the old cookie.
    setTimeout(() => renewals.delete(refreshToken), result.ok ? 30_000 : 0).unref();
  });
  return started;
}
