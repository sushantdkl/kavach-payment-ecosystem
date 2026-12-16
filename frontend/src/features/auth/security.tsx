"use client";
import { useActionState } from "react";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Notice } from "@/components/ui/panel";
import { Pin, NewPin } from "./pin";
import { quickLogin, recover, securityAction } from "./actions";

export function BackupCode({ code }: { code: string }) {
  return (
    <Notice tone="good">
      <h2>Save your recovery code</h2>
      <code className="my-3 block select-all break-all font-mono">{code}</code>
      Keep this one-time code somewhere private. You’ll need it if you forget your password. It won’t appear again.
    </Notice>
  );
}
export function QuickLogin({ next }: { next: string }) {
  const [state, action] = useActionState(quickLogin, {});
  return (
    <details className="mb-5 border-y border-border py-1">
      <summary className="font-semibold text-accent">Sign in with MPIN</summary>
      <form action={action} className="grid gap-4 py-3">
        <input type="hidden" name="next" value={next} />
        <Pin label="Sign-in MPIN" error={state.message} />
        <Button>Unlock wallet</Button>
      </form>
    </details>
  );
}
export function Recover() {
  const [state, action] = useActionState(recover, {});
  return (
    <form action={action} className="grid gap-4">
      <p>
        Use the one-time code you saved during registration or in account settings. Resetting signs out every device.
      </p>
      {state.message && <Notice tone="bad">{state.message}</Notice>}
      <Field name="email" type="email" autoComplete="username" defaultValue={state.email} label="Email" required />
      <Field name="code" type="password" autoComplete="off" label="Recovery code" required />
      <Field name="password" label="New password" type="password" minLength={6} autoComplete="new-password" required />
      <Field name="repeat" label="Repeat password" type="password" minLength={6} autoComplete="new-password" required />
      <Button>Reset password</Button>
    </form>
  );
}
const labels = {
  pin: "Save MPIN",
  trust: "Trust this browser",
  forget: "Forget this browser",
  code: "Create recovery code",
};
export function SecurityForm({ kind }: { kind: keyof typeof labels }) {
  const [state, action] = useActionState(securityAction, {});
  return (
    <form action={action} className="grid gap-4">
      <input type="hidden" name="kind" value={kind} />
      {state.message && <Notice tone={state.done ? "good" : "bad"}>{state.message}</Notice>}
      {state.code && <BackupCode code={state.code} />}
      {kind !== "forget" && (
        <Field name="password" label="Account password" type="password" autoComplete="current-password" required />
      )}
      {kind === "pin" && <NewPin />}
      <Button look={kind === "pin" ? "primary" : "quiet"}>{labels[kind]}</Button>
    </form>
  );
}
