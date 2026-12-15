import "server-only";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { cache } from "react";
import { type Session, validate } from "./auth";
import { ACCESS } from "./cookies";

/** The signed-in person, checked with the login service once per page load. */
export const currentSession = cache(async (): Promise<Session> => {
  const token = (await cookies()).get(ACCESS)?.value;
  if (!token) throw new Error("The sign-in service did not answer.");
  const result = await validate(token);
  if (result.ok) return result.data;
  if (result.problem.status === 401) redirect("/sign-in?ended=1");
  throw new Error(result.problem.message);
});
