"use server";

import { redirect } from "next/navigation";
import { paisa } from "@/lib/money";
import { call } from "@/services/payment-api";

export type Draft = { email: string; name: string; amount: number; typed: string; note: string };
export type SendState = { message?: string; field?: string; draft?: Draft; email?: string; typed?: string; note?: string };
export type AddState = { message?: string; typed?: string };

const text = (form: FormData, name: string) => String(form.get(name) ?? "").trim();
const NOT_AMOUNT = "Enter an amount in rupees, such as 250 or 99.50.";

export async function addMoney(_: AddState, form: FormData): Promise<AddState> {
  const typed = text(form, "amount");
  const amount = paisa(typed);
  if (amount === null) return { message: NOT_AMOUNT, typed };
  const result = await call<{ transaction_id: string }>("/v1/wallet/top-ups", { body: { amount }, key: text(form, "key") });
  if (!result.ok) return { message: result.problem.message, typed };
  redirect(`/customer/history/${result.data.transaction_id}?done=1`);
}

/** First finds the person, so that the sender can check the name before any money moves. */
export async function review(_: SendState, form: FormData): Promise<SendState> {
  const email = text(form, "email");
  const typed = text(form, "amount");
  const note = text(form, "note");
  const kept = { email, typed, note };
  if (form.get("back")) return kept;
  const amount = paisa(typed);
  if (!amount) return { ...kept, message: NOT_AMOUNT, field: "amount" };
  const found = await call<{ email: string; full_name: string }>(`/v1/recipients?email=${encodeURIComponent(email)}`);
  if (!found.ok) return { ...kept, message: found.problem.message, field: "email" };
  return { ...kept, draft: { email: found.data.email, name: found.data.full_name, amount, typed, note } };
}

export async function send(_: { message?: string }, form: FormData): Promise<{ message?: string }> {
  const body = { email: text(form, "email"), amount: Number(text(form, "paisa")), note: text(form, "note") };
  const result = await call<{ transaction_id: string }>("/v1/transfers", { body, key: text(form, "key") });
  if (!result.ok) return { message: result.problem.message };
  redirect(`/customer/history/${result.data.transaction_id}?done=1`);
}
