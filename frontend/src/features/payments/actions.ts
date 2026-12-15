"use server";

import { redirect } from "next/navigation";
import { call } from "@/services/payment-api";

export type PayState = { message?: string };

const text = (form: FormData, name: string) => String(form.get(name) ?? "").trim();
const REFERENCE = /pay_[A-Za-z0-9]{10,60}/;

/** Takes a reference or a whole payment link. */
export async function findPayment(_: PayState, form: FormData): Promise<PayState> {
  const found = REFERENCE.exec(text(form, "reference"));
  if (!found) return { message: "Enter a payment link or a reference that starts with pay_." };
  redirect(`/pay/${found[0]}`);
}

export async function pay(_: PayState, form: FormData): Promise<PayState> {
  const path = `/v1/payments/${encodeURIComponent(text(form, "reference"))}/pay`;
  const result = await call<{ transaction_id: string }>(path, { method: "POST", key: text(form, "key") });
  if (!result.ok) return { message: result.problem.message };
  redirect(`/customer/history/${result.data.transaction_id}?done=1`);
}
