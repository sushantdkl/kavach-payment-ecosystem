"use client";

import { useActionState } from "react";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Notice } from "@/components/ui/panel";
import { changePassword } from "./actions";

export function PasswordForm() {
  const [state, action] = useActionState(changePassword, {});
  const named = state.field === "current" || state.field === "new";
  const error = (field: string) => (state.field === field ? state.message : undefined);
  return (
    <form action={action} className="grid gap-5">
      {state.message && !named && <Notice tone={state.done ? "good" : "bad"}>{state.message}</Notice>}
      <Field label="Current password" name="current" type="password" autoComplete="current-password" required error={error("current")} />
      <Field label="New password" name="new" type="password" autoComplete="new-password" required error={error("new")} hint="Use 15 characters or more. A short phrase works well." />
      <div>
        <Button>Change password</Button>
      </div>
    </form>
  );
}
