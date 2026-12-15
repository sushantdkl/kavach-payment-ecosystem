import "server-only";
import { config } from "@/config/server";
import { needs } from "@/lib/session";

/**
 * Kavach has no customers and does not know our sign-in. This server checks the person's role, then
 * calls Kavach with its own token. The payment platform never calls Kavach, so it works without it.
 */
export type Answer<T> = { ok: true; data: T } | { ok: false; message: string };

async function ask<T>(path: string, init: RequestInit = {}): Promise<Answer<T>> {
  if (!config.kavachUrl) return { ok: false, message: "Kavach is not connected to this website." };
  try {
    const reply = await fetch(config.kavachUrl + path, {
      ...init,
      headers: { ...init.headers, Authorization: `Bearer ${config.kavachToken}` },
      cache: "no-store",
      signal: AbortSignal.timeout(8_000),
    });
    if (reply.ok) return { ok: true, data: (reply.status === 204 ? undefined : await reply.json()) as T };
    const body = await reply.json().catch(() => ({}));
    const why = typeof body.detail === "string" ? body.detail : "it refused the request";
    return { ok: false, message: `Kavach answered: ${why}.` };
  } catch {
    return { ok: false, message: "Kavach is not answering. Payments are not affected." };
  }
}

export async function see<T>(path: string): Promise<Answer<T>> {
  await needs("see_kavach");
  return ask<T>(path);
}

export async function operate(path: string, method: "POST" | "PATCH", body?: object): Promise<Answer<unknown>> {
  const { account_id } = await needs("operate_kavach");
  return ask(path, {
    method,
    headers: { "X-Actor": account_id, ...(body && { "Content-Type": "application/json" }) },
    body: body && JSON.stringify(body),
  });
}
