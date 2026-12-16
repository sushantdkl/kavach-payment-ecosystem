import "server-only";
import { createHmac, randomUUID, timingSafeEqual } from "node:crypto";
import { cookies } from "next/headers";
import { ACCESS } from "@/lib/cookies";

// A review is valid only in this session, for this exact payment and one idempotency key.
// The payment API independently checks the MPIN and financial rules on submission.
async function signature(key: string, to: string, amount: number, note: string) {
  const session = (await cookies()).get(ACCESS)?.value;
  if (!session) return null;
  return createHmac("sha256", session)
    .update(JSON.stringify(["payment-review", key, to, amount, note]))
    .digest();
}

export async function reviewToken(to: string, amount: number, note = "") {
  const key = randomUUID() + "." + Date.now();
  const mac = await signature(key, to, amount, note);
  return mac ? key + "." + mac.toString("hex") : "";
}

export async function paymentKey(token: string, to: string, amount: number, note = "") {
  const [key, issued, mac, ...rest] = token.split(".");
  if (!key || !issued || !mac || rest.length || !/^[0-9a-f]{64}$/.test(mac)) return null;
  const age = Date.now() - Number(issued);
  if (!Number.isFinite(age) || age < 0 || age > 300_000) return null;
  const expected = await signature(key + "." + issued, to, amount, note);
  return expected && timingSafeEqual(expected, Buffer.from(mac, "hex")) ? key : null;
}
