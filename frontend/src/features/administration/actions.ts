"use server";

import { revalidatePath } from "next/cache";
import { call } from "@/services/payment-api";

export type StaffState = { message?: string };

const text = (form: FormData, name: string) => String(form.get(name) ?? "").trim();

/** The platform checks the role of the person again and writes every change to the audit log. */
async function change(path: string, method: "PUT" | "POST", body: object | undefined, page: string, seconds?: number): Promise<StaffState> {
  const result = await call(path, { method, body, seconds });
  if (!result.ok) return { message: result.problem.message };
  revalidatePath(page, "layout");
  return {};
}

export async function setFrozen(_: StaffState, form: FormData) {
  const id = encodeURIComponent(text(form, "id"));
  return change(`/v1/admin/customers/${id}/status`, "PUT", { frozen: text(form, "frozen") === "1" }, "/admin/customers");
}

export async function setRole(_: StaffState, form: FormData) {
  const id = encodeURIComponent(text(form, "id"));
  return change(`/v1/admin/customers/${id}/role`, "PUT", { role: text(form, "role") }, "/admin/customers");
}

export async function decideMerchant(_: StaffState, form: FormData) {
  const id = encodeURIComponent(text(form, "id"));
  return change(`/v1/admin/merchants/${id}/status`, "PUT", { status: text(form, "status") }, "/admin/merchants");
}

export async function reconcile() {
  return change("/v1/admin/reconciliations", "POST", undefined, "/admin/ledger", 125);
}
