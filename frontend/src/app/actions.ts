"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import * as auth from "@/lib/auth";
import { ACCESS, REFRESH, tokenCookies } from "@/lib/cookies";

/** What a form shows after a refusal. Passwords are never sent back. */
export type FormState = { message?: string; field?: string; email?: string; fullName?: string };

const text = (form: FormData, name: string) => String(form.get(name) ?? "");

async function enter(email: string, password: string): Promise<auth.Problem | null> {
  const result = await auth.login({ email, password });
  if (!result.ok) return result.problem;
  const jar = await cookies();
  for (const c of tokenCookies(result.data)) jar.set(c);
  return null;
}

export async function signIn(_: FormState, form: FormData): Promise<FormState> {
  const email = text(form, "email").trim();
  const problem = await enter(email, text(form, "password"));
  if (problem) return { message: problem.message, field: problem.field, email };
  redirect("/wallet");
}

export async function createAccount(_: FormState, form: FormData): Promise<FormState> {
  const email = text(form, "email").trim();
  const fullName = text(form, "full_name").trim();
  const password = text(form, "password");
  const created = await auth.register({ email, full_name: fullName, password });
  if (!created.ok) {
    const { message, field } = created.problem;
    return { message, field, email, fullName };
  }
  if (await enter(email, password)) redirect("/sign-in");
  redirect("/wallet");
}

async function leave(end: (token: string) => Promise<auth.Result<void>>) {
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
  await leave(auth.logout);
}

export async function signOutEverywhere() {
  await leave(auth.logoutEverywhere);
}
