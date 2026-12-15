import "server-only";
import { cookies } from "next/headers";
import { notFound, redirect } from "next/navigation";
import { cache } from "react";
import { validate } from "@/services/payment-api";
import type { Permission, Session } from "@/types/payment";
import { ACCESS } from "./cookies";

/** The signed-in person, checked with the platform once per page load. */
export const currentSession = cache(async (): Promise<Session> => {
  const token = (await cookies()).get(ACCESS)?.value;
  if (!token) throw new Error("The sign-in service did not answer.");
  const result = await validate(token);
  if (result.ok) return result.data;
  if (result.problem.status === 401) redirect("/sign-in?ended=1");
  throw new Error(result.problem.message);
});

/** Staff pages do not exist for anybody else. The platform checks every request again. */
export async function needs(permission: Permission): Promise<Session> {
  const session = await currentSession();
  if (!session.permissions.includes(permission)) notFound();
  return session;
}
