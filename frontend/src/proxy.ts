import { type NextRequest, NextResponse } from "next/server";
import { renew } from "@/lib/auth";
import { ACCESS, REFRESH, tokenCookies } from "@/lib/cookies";

/** Runs before every wallet page and action: renews the access token, or asks for a sign-in. */
export async function proxy(request: NextRequest) {
  if (request.cookies.has(ACCESS)) return NextResponse.next();
  const refresh = request.cookies.get(REFRESH)?.value;
  if (!refresh) return NextResponse.redirect(new URL("/sign-in", request.url), 303);

  const result = await renew(refresh);
  if (!result.ok) {
    // The page itself explains an outage. Only a real refusal signs the person out.
    if (result.problem.status !== 401) return NextResponse.next();
    const away = NextResponse.redirect(new URL("/sign-in?ended=1", request.url), 303);
    away.cookies.delete(REFRESH);
    return away;
  }
  const fresh = tokenCookies(result.data);
  for (const c of fresh) request.cookies.set(c.name, c.value);
  const response = NextResponse.next({ request: { headers: request.headers } });
  for (const c of fresh) response.cookies.set(c);
  return response;
}

export const config = { matcher: ["/wallet/:path*"] };
