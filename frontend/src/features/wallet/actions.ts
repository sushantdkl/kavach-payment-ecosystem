"use server";

import { redirect } from "next/navigation";
import { paymentKey, reviewToken } from "@/features/payments/review";
import { paisa } from "@/lib/money";
import { call } from "@/services/payment-api";

export type Draft = {
  token: string;
  id: string;
  email: string;
  name: string;
  amount: number;
  typed: string;
  note: string;
};
export type SendState = {
  message?: string;
  field?: string;
  draft?: Draft;
  email?: string;
  typed?: string;
  note?: string;
};
export type AddState = { message?: string; typed?: string };

const text = (form: FormData, name: string) => String(form.get(name) ?? "").trim();
const NOT_AMOUNT = "Enter an amount in rupees, such as 250 or 99.50.";

export async function addMoney(_: AddState, form: FormData): Promise<AddState> {
  const typed = text(form, "amount");
  const amount = paisa(typed);
  if (amount === null) return { message: NOT_AMOUNT, typed };
  const result = await call<{ transaction_id: string }>("/v1/wallet/top-ups", {
    body: { amount },
    key: text(form, "key"),
  });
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
  const [found, wallet] = await Promise.all([
    call<{ pay_id: string; name: string }>("/v1/recipients?to=" + encodeURIComponent(email)),
    call<{ balance: number }>("/v1/wallet"),
  ]);
  if (!found.ok) return { ...kept, message: found.problem.message, field: "email" };
  if (!wallet.ok) return { ...kept, message: wallet.problem.message, field: "amount" };
  if (amount > wallet.data.balance)
    return { ...kept, message: "Your balance is too low for this payment.", field: "amount" };
  if (amount > 1_000_000_000) return { ...kept, message: "Enter at most one crore rupees.", field: "amount" };
  const token = await reviewToken(found.data.pay_id, amount, note);
  return { ...kept, draft: { token, email, id: found.data.pay_id, name: found.data.name, amount, typed, note } };
}

export async function send(_: { message?: string }, form: FormData): Promise<{ message?: string }> {
  const to = text(form, "to");
  if (!/^K[PM][0-9]{10}$/.test(to)) return { message: "Review the recipient again." };
  const shop = to.startsWith("KM");
  const body = {
    ...(shop ? {} : { to }),
    amount: Number(text(form, "paisa")),
    note: text(form, "note"),
    pin: text(form, "pin"),
  };
  const key = await paymentKey(text(form, "review"), to, body.amount, body.note);
  if (!key) return { message: "Review the payment again. Choose Change to check the recipient and amount." };
  const result = await call<{ transaction_id: string }>(shop ? "/v1/shops/" + to + "/payments" : "/v1/transfers", {
    body,
    key,
  });
  if (!result.ok) return { message: result.problem.message };
  redirect("/customer/history/" + result.data.transaction_id + "?done=1");
}
