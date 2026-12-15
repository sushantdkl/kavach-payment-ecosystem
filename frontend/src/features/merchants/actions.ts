"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { paisa } from "@/lib/money";
import { call } from "@/services/payment-api";

export type ShopState = { message?: string; field?: string; values?: Record<string, string>; secret?: string; done?: string };

const text = (form: FormData, name: string) => String(form.get(name) ?? "").trim();
const NOT_AMOUNT = "Enter an amount in rupees, such as 250 or 99.50.";

export async function openShop(_: ShopState, form: FormData): Promise<ShopState> {
  const values = { name: text(form, "name"), category: text(form, "category") };
  const result = await call("/v1/merchant", { body: values });
  if (!result.ok) return { message: result.problem.message, field: result.problem.field, values };
  redirect("/merchant");
}

export async function askPayment(_: ShopState, form: FormData): Promise<ShopState> {
  const values = { amount: text(form, "amount"), description: text(form, "description"), order_ref: text(form, "order_ref"), expires: text(form, "expires") };
  const amount = paisa(values.amount);
  if (!amount) return { message: NOT_AMOUNT, field: "amount", values };
  const body = { amount, description: values.description, order_ref: values.order_ref, expires_in_minutes: Number(values.expires) || 60 };
  const result = await call<{ reference: string }>("/v1/merchant/payments", { body, key: text(form, "key") });
  if (!result.ok) return { message: result.problem.message, field: result.problem.field, values };
  redirect(`/merchant/payments/${result.data.reference}`);
}

export async function cancelPayment(_: ShopState, form: FormData): Promise<ShopState> {
  const reference = encodeURIComponent(text(form, "reference"));
  const result = await call(`/v1/merchant/payments/${reference}/cancel`, { method: "POST" });
  if (!result.ok) return { message: result.problem.message };
  revalidatePath(`/merchant/payments/${reference}`);
  return {};
}

export async function refund(_: ShopState, form: FormData): Promise<ShopState> {
  const reference = encodeURIComponent(text(form, "reference"));
  const values = { amount: text(form, "amount"), reason: text(form, "reason") };
  const amount = paisa(values.amount);
  if (!amount) return { message: NOT_AMOUNT, field: "amount", values };
  const result = await call(`/v1/merchant/payments/${reference}/refunds`, { body: { amount, reason: values.reason }, key: text(form, "key") });
  if (!result.ok) return { message: result.problem.message, field: result.problem.field, values };
  redirect(`/merchant/payments/${reference}?refunded=1`);
}

export async function addKey(_: ShopState, form: FormData): Promise<ShopState> {
  const result = await call<{ key: string }>("/v1/merchant/keys", { body: { name: text(form, "name") } });
  if (!result.ok) return { message: result.problem.message };
  revalidatePath("/merchant/developers");
  return { secret: result.data.key };
}

export async function addWebhook(_: ShopState, form: FormData): Promise<ShopState> {
  const result = await call<{ secret: string }>("/v1/merchant/webhooks", { body: { url: text(form, "url") } });
  if (!result.ok) return { message: result.problem.message };
  revalidatePath("/merchant/developers");
  return { secret: result.data.secret };
}

async function remove(path: string) {
  const result = await call(path, { method: "DELETE" });
  if (!result.ok && result.problem.status !== 404) throw new Error(result.problem.message);
  revalidatePath("/merchant/developers");
}

export async function revokeKey(form: FormData) {
  await remove(`/v1/merchant/keys/${encodeURIComponent(text(form, "id"))}`);
}

export async function removeWebhook(form: FormData) {
  await remove(`/v1/merchant/webhooks/${encodeURIComponent(text(form, "id"))}`);
}
