"use server";

import { revalidatePath } from "next/cache";
import { operate } from "@/services/kavach-api";

export type OperateState = { message?: string; done?: string };

const text = (form: FormData, name: string) => String(form.get(name) ?? "").trim();
const path = (form: FormData) => `/v1/services/${encodeURIComponent(text(form, "service"))}`;

async function run(where: string, method: "POST" | "PATCH", body: object | undefined, done: string): Promise<OperateState> {
  const result = await operate(where, method, body);
  if (!result.ok) return { message: result.message };
  revalidatePath("/kavach", "layout");
  return { done };
}

export async function changeSettings(_: OperateState, form: FormData): Promise<OperateState> {
  const headroom = text(form, "headroom");
  return run(
    path(form),
    "PATCH",
    {
      mode: text(form, "mode"),
      headroom: headroom === "adaptive" ? headroom : Number(headroom),
      anomaly_guard: form.get("anomaly_guard") === "on",
      smallest: Number(text(form, "smallest")),
      largest: Number(text(form, "largest")),
    },
    "Saved. Kavach uses this from its next decision.",
  );
}

export async function fixPods(_: OperateState, form: FormData): Promise<OperateState> {
  const manual = Number(text(form, "manual"));
  const manual_minutes = Number(text(form, "minutes")) || 30;
  return run(path(form), "PATCH", { manual, manual_minutes }, manual ? "Saved." : "Kavach decides again.");
}

export async function train(_: OperateState, form: FormData): Promise<OperateState> {
  return run(`${path(form)}/trainings`, "POST", undefined, "Asked. The trainer starts within a minute, unless an experiment is running.");
}

export async function rollBack(_: OperateState, form: FormData): Promise<OperateState> {
  return run(`${path(form)}/models/roll-back?kind=${text(form, "kind")}`, "POST", undefined, "The previous model is in use again, or Kavach only reacts if there was none.");
}
