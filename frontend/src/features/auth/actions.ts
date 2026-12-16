"use server";

import { revalidatePath } from "next/cache";
import { cookies, headers } from "next/headers";
import { redirect } from "next/navigation";
import { ACCESS, REFRESH, DEVICE, shared, tokenCookies } from "@/lib/cookies";
import { nextPage } from "@/lib/next-page";
import * as api from "@/services/payment-api";

/** What a form shows after a refusal. Passwords are never sent back. */
export type FormState = {
  message?: string;
  field?: string;
  email?: string;
  fullName?: string;
  done?: boolean;
  code?: string;
};

const text = (form: FormData, name: string) => String(form.get(name) ?? "");

async function enter(email: string, password: string): Promise<api.Problem | null> {
  const result = await api.login({ email, password });
  if (!result.ok) return result.problem;
  const jar = await cookies();
  for (const c of tokenCookies(result.data)) jar.set(c);
  return null;
}

export async function signIn(_: FormState, form: FormData): Promise<FormState> {
  const email = text(form, "email").trim();
  const problem = await enter(email, text(form, "password"));
  if (problem) return { message: problem.message, field: problem.field, email };
  redirect(nextPage(form.get("next")));
}

export async function createAccount(_: FormState, form: FormData): Promise<FormState> {
  const email = text(form, "email").trim();
  const fullName = text(form, "full_name").trim();
  const password = text(form, "password");
  const pin = text(form, "pin");
  if (pin !== text(form, "confirm")) return { email, fullName, message: "The MPINs do not match.", field: "pin" };
  const created = await api.register({ email, full_name: fullName, password, pin });
  if (!created.ok) {
    const { message, field } = created.problem;
    return { message, field, email, fullName };
  }
  const problem = await enter(email, password);
  return { code: created.data.recovery_code, done: !problem };
}

async function leave(end: (token: string) => Promise<api.Result<void>>) {
  const jar = await cookies();
  const token = jar.get(ACCESS)?.value;
  if (token) {
    const result = await end(token);
    // Saying "signed out" while the session still works would be false.
    if (!result.ok && result.problem.status !== 401) throw new Error(result.problem.message);
  }
  jar.delete(ACCESS);
  jar.delete(REFRESH);
  redirect("/sign-in");
}

export async function signOut() {
  await leave(api.logout);
}

export async function signOutEverywhere() {
  (await cookies()).delete(DEVICE);
  await leave(api.logoutEverywhere);
}

export async function changePassword(_: FormState, form: FormData): Promise<FormState> {
  const body = { current: text(form, "current"), new: text(form, "new") };
  const result = await api.call("/v1/auth/password", { body });
  if (!result.ok) return { message: result.problem.message, field: result.problem.field };
  revalidatePath("/customer/security");
  (await cookies()).delete(DEVICE);
  return { done: true, message: "Your password was changed. Other devices were signed out." };
}

export async function endSession(form: FormData) {
  await api.call(`/v1/auth/sessions/${encodeURIComponent(text(form, "id"))}`, { method: "DELETE" });
  revalidatePath("/customer/security");
}

export async function quickLogin(_: FormState, form: FormData): Promise<FormState> {
  const jar = await cookies();
  const device_token = jar.get(DEVICE)?.value;
  if (!device_token) return { message: "Use your password to sign in." };
  const result = await api.request<import("@/types/payment").Tokens>("/v1/auth/login-pin", {
    body: { device_token, pin: text(form, "pin") },
    address: await api.address(),
    agent: (await headers()).get("user-agent") ?? undefined,
  });
  if (!result.ok) {
    if (result.problem.code === "unknown_device") jar.delete(DEVICE);
    return { message: result.problem.message };
  }
  for (const c of tokenCookies(result.data)) jar.set(c);
  redirect(nextPage(form.get("next")));
}

export async function recover(_: FormState, form: FormData): Promise<FormState> {
  const email = text(form, "email").trim(),
    password = text(form, "password");
  if (password !== text(form, "repeat")) return { email, message: "The passwords do not match." };
  const result = await api.request("/v1/auth/recover", {
    body: { email, password, code: text(form, "code") },
    address: await api.address(),
  });
  if (!result.ok) return { email, message: result.problem.message };
  const jar = await cookies();
  for (const name of [DEVICE, ACCESS, REFRESH]) jar.delete(name);
  redirect("/sign-in?reset=1");
}

export async function securityAction(_: FormState, form: FormData): Promise<FormState> {
  const password = text(form, "password"),
    kind = text(form, "kind");
  const jar = await cookies();
  if (kind === "forget") {
    const device_token = jar.get(DEVICE)?.value;
    if (device_token) {
      const result = await api.request("/v1/auth/devices/forget", { body: { device_token } });
      if (!result.ok) return { message: result.problem.message };
    }
    jar.delete(DEVICE);
  } else if (kind === "pin") {
    const pin = text(form, "pin");
    if (pin !== text(form, "confirm")) return { message: "The MPINs do not match." };
    const result = await api.call("/v1/auth/pin", { method: "PUT", body: { password, pin } });
    if (!result.ok) return { message: result.problem.message };
    jar.delete(DEVICE);
  } else if (kind === "trust") {
    const result = await api.call<{ device_token: string }>("/v1/auth/devices", { body: { password } });
    if (!result.ok) return { message: result.problem.message };
    jar.set(DEVICE, result.data.device_token, { ...shared, sameSite: "strict", maxAge: 90 * 86400 });
  } else if (kind === "code") {
    const result = await api.call<{ recovery_code: string }>("/v1/auth/recovery-code", { body: { password } });
    if (!result.ok) return { message: result.problem.message };
    revalidatePath("/customer/security");
    return { done: true, code: result.data.recovery_code };
  } else return { message: "Unknown action." };
  revalidatePath("/customer/security");
  return {
    done: true,
    message:
      kind === "pin"
        ? "MPIN saved. Quick sign-in is off on all devices."
        : kind === "trust"
          ? "Quick sign-in enabled."
          : "This browser was forgotten.",
  };
}
