"use server";

import { paymentKey } from "./review";
import { redirect } from "next/navigation";
import { call } from "@/services/payment-api";

export type PayState = { message?: string };

const text = (form: FormData, name: string) => String(form.get(name) ?? "").trim();

export async function findPayment(_: PayState, form: FormData): Promise<PayState> {
  const result = await call<{ kind: string; reference: string; pay_id: string; amount: number | null }>("/v1/codes", {
    body: { text: text(form, "reference") },
  });
  if (!result.ok) return { message: result.problem.message };
  const code = result.data;
  if (code.kind === "payment") redirect("/pay/" + code.reference);
  redirect("/customer/send?to=" + code.pay_id + (code.amount ? "&amount=" + code.amount : ""));
}

export async function pay(_: PayState, form: FormData): Promise<PayState> {
  const reference = text(form, "reference");
  const amount = Number(text(form, "amount"));
  const key = await paymentKey(text(form, "review"), reference, amount);
  if (!key) return { message: "Reload this page to review the payment again." };
  const path = `/v1/payments/${encodeURIComponent(reference)}/pay`;
  const result = await call<{ transaction_id: string }>(path, {
    body: { amount, pin: text(form, "pin") },
    key,
  });
  if (!result.ok) return { message: result.problem.message };
  redirect(`/customer/history/${result.data.transaction_id}?done=1`);
}
