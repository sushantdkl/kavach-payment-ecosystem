import type { Metadata } from "next";
import { signOut, signOutEverywhere } from "@/app/actions";
import { Button } from "@/components/button";
import { currentSession } from "@/lib/session";

export const metadata: Metadata = { title: "Account" };

const day = new Intl.DateTimeFormat("en-GB", { dateStyle: "long", timeZone: "Asia/Kathmandu" });

export default async function Page() {
  const session = await currentSession();
  const details = [
    ["Name", session.full_name],
    ["Email", session.email],
    ["Signed in until", day.format(new Date(session.session_expires_at))],
  ];
  return (
    <div className="max-w-[560px]">
      <h1 className="mb-6">Account</h1>
      <dl>
        {details.map(([name, value]) => (
          <div key={name} className="flex justify-between gap-6 border-b border-border py-4">
            <dt className="shrink-0 text-muted">{name}</dt>
            <dd className="min-w-0 text-right font-semibold break-words">{value}</dd>
          </div>
        ))}
      </dl>
      <div className="mt-8 flex flex-wrap gap-3">
        <form action={signOut}>
          <Button look="quiet">Sign out</Button>
        </form>
        <form action={signOutEverywhere}>
          <Button look="danger">Sign out on every device</Button>
        </form>
      </div>
    </div>
  );
}
