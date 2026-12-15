import "server-only";
import { redirect } from "next/navigation";
import { cache } from "react";
import { call } from "@/services/payment-api";
import type { Merchant } from "@/types/payment";

/** The shop of the signed-in person. Without one, they are asked to open it. */
export const currentShop = cache(async (): Promise<Merchant> => {
  const result = await call<Merchant>("/v1/merchant");
  if (result.ok) return result.data;
  if ([403, 404].includes(result.problem.status)) redirect("/merchant/open");
  throw new Error(result.problem.message);
});
