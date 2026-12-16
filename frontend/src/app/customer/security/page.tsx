import type { Metadata } from "next";
import { Button } from "@/components/ui/button";
import { Details, PageTitle, Panel } from "@/components/ui/panel";
import { endSession, signOut, signOutEverywhere } from "@/features/auth/actions";
import { PasswordForm } from "@/features/auth/password-form";
import { browser, onDay, onDayAtTime, words } from "@/lib/format";
import { currentSession } from "@/lib/session";
import { load } from "@/services/payment-api";
import { cookies } from "next/headers";
import { DEVICE } from "@/lib/cookies";
import { SecurityForm } from "@/features/auth/security";
import type { Device } from "@/types/payment";

export const metadata: Metadata = { title: "Account and security" };

export default async function SecurityPage() {
  const [session, devices, security] = await Promise.all([
    currentSession(),
    load<Device[]>("/v1/auth/sessions"),
    load<{ pin: boolean; trusted_devices: number; recovery_code_at: string | null }>("/v1/auth/security"),
  ]);
  return (
    <>
      <PageTitle
        action={
          <form action={signOut}>
            <Button look="quiet">Sign out</Button>
          </form>
        }
      >
        Account and security
      </PageTitle>
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <div className="grid gap-6">
          <Panel title={security.pin ? "Change or reset MPIN" : "Set up MPIN"}>
            <SecurityForm kind="pin" />
          </Panel>
          <Panel title="Quick sign-in">
            <p className="mb-4 text-muted">
              Trusted browsers · {security.trusted_devices}. Only enable this on a private device. Sign out everywhere
              to remove all trusted browsers.
            </p>
            {security.pin ? (
              <SecurityForm kind={(await cookies()).has(DEVICE) ? "forget" : "trust"} />
            ) : (
              "Set an MPIN first."
            )}
          </Panel>
          <Panel title="Account recovery">
            <p className="mb-4 text-muted">
              {security.recovery_code_at
                ? "Creating a new code invalidates the previous one."
                : "Create a one-time code before you lose access."}
            </p>
            <SecurityForm kind="code" />
          </Panel>
          <Panel title="Your details">
            <Details
              rows={[
                ["Name", session.full_name],
                ["Email", session.email],
                ["Role", words(session.role)],
                ["Signed in until", onDay(session.session_expires_at)],
              ]}
            />
          </Panel>
          <Panel title="Change your password">
            <PasswordForm />
          </Panel>
        </div>
        <Panel title="Where you are signed in" flush>
          <ul>
            {devices.map((d) => (
              <li key={d.id} className="flex items-center justify-between gap-4 border-b border-border px-6 py-4">
                <div className="min-w-0">
                  <p className="font-semibold">{browser(d.user_agent)}</p>
                  <p className="text-[13px] text-muted">Last used {onDayAtTime(d.last_used_at)}</p>
                </div>
                {d.current ? (
                  <span className="text-[13px] text-muted">This device</span>
                ) : (
                  <form action={endSession}>
                    <input type="hidden" name="id" value={d.id} />
                    <Button look="quiet" size="small">
                      Sign out
                    </Button>
                  </form>
                )}
              </li>
            ))}
          </ul>
          <form action={signOutEverywhere} className="p-6">
            <Button look="danger">Sign out on every device</Button>
          </form>
        </Panel>
      </div>
    </>
  );
}
