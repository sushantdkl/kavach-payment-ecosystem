import { cookies } from "next/headers";
import { DEVICE } from "@/lib/cookies";
import { QuickLogin } from "@/features/auth/security";
import Link from "next/link";
import type { Metadata } from "next";
import { Entry } from "@/components/layouts/entry";
import { SignInForm } from "@/features/auth/sign-in-form";
import { nextPage } from "@/lib/next-page";

export const metadata: Metadata = { title: "Sign in" };

export default async function Page({ searchParams }: PageProps<"/sign-in">) {
  const { ended, next, reset } = await searchParams;
  return (
    <Entry
      title="Sign in"
      photo={{
        src: "/photos/peacock-window.jpg",
        alt: "A carved wooden window in the shape of a peacock, set in a brick wall",
      }}
    >
      {reset && (
        <p role="status" className="mb-4 text-pos">
          Password reset. Sign in and create a new recovery code.
        </p>
      )}
      {(await cookies()).has(DEVICE) && <QuickLogin next={nextPage(next)} />}
      <SignInForm notice={ended ? "Your session has ended. Sign in again." : undefined} next={nextPage(next)} />
      <Link href="/recover" className="mt-2 inline-block py-2 font-semibold text-accent">
        Forgot password?
      </Link>
    </Entry>
  );
}
