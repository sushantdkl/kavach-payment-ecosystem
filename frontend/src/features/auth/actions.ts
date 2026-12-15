"use server";

import { revalidatePath } from "next/cache";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { ACCESS, REFRESH, tokenCookies } from "@/lib/cookies";
import { nextPage } from "@/lib/next-page";
import * as api from "@/services/payment-api";

/** What a form shows after a refusal. Passwords are never sent back. */
export type FormState = { message?: string; field?: string; email?: string; fullName?: string; done?: boolean };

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
  const created = await api.register({ email, full_name: fullName, password });
  if (!created.ok) {
    const { message, field } = created.problem;
    return { message, field, email, fullName };
  }
  if (await enter(email, password)) redirect("/sign-in");
  redirect(nextPage(form.get("next")));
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
  await leave(api.logoutEverywhere);
}

export async function changePassword(_: FormState, form: FormData): Promise<FormState> {
  const body = { current: text(form, "current"), new: text(form, "new") };
  const result = await api.call("/v1/auth/password", { body });
  if (!result.ok) return { message: result.problem.message, field: result.problem.field };
  revalidatePath("/customer/security");
  return { done: true, message: "Your password was changed. Other devices were signed out." };
}

export async function endSession(form: FormData) {
  await api.call(`/v1/auth/sessions/${encodeURIComponent(text(form, "id"))}`, { method: "DELETE" });
  revalidatePath("/customer/security");
}
