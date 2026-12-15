import { type NextRequest, NextResponse } from "next/server";
import { ACCESS, REFRESH, tokenCookies } from "@/lib/cookies";
import { renew } from "@/services/payment-api";

/** Runs before every private page and action: renews the access token, or asks for a sign-in. */
export async function proxy(request: NextRequest) {
  if (request.cookies.has(ACCESS)) return NextResponse.next();
  const { pathname, search } = request.nextUrl;
  const signIn = `/sign-in?next=${encodeURIComponent(pathname + search)}`;
  const refresh = request.cookies.get(REFRESH)?.value;
  if (!refresh) return NextResponse.redirect(new URL(signIn, request.url), 303);

  const result = await renew(refresh);
  if (!result.ok) {
    // The page itself explains an outage. Only a real refusal signs the person out.
    if (result.problem.status !== 401) return NextResponse.next();
    const away = NextResponse.redirect(new URL(`${signIn}&ended=1`, request.url), 303);
    away.cookies.delete(REFRESH);
    return away;
  }
  const fresh = tokenCookies(result.data);
  for (const c of fresh) request.cookies.set(c.name, c.value);
  const response = NextResponse.next({ request: { headers: request.headers } });
  for (const c of fresh) response.cookies.set(c);
  return response;
}

export const config = {
  matcher: ["/customer/:path*", "/merchant/:path*", "/admin/:path*", "/kavach/:path*", "/pay/:path*"],
};
