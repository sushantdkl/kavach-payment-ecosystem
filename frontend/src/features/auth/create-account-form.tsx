"use client";

import Link from "next/link";
import { useActionState } from "react";
import { createAccount } from "./actions";
import { Button } from "@/components/ui/button";
import { NewPin } from "./pin";
import { BackupCode } from "./security";
import { ButtonLink } from "@/components/ui/button";
import { Field } from "@/components/ui/field";

export function CreateAccountForm({ next }: { next: string }) {
  const [state, action] = useActionState(createAccount, {});
  if (state.code)
    return (
      <div className="grid gap-5">
        <BackupCode code={state.code} />
        <ButtonLink href={state.done ? next : "/sign-in"}>I saved my code</ButtonLink>
      </div>
    );
  const error = (field: string) => (state.field === field ? state.message : undefined);
  return (
    <form action={action} className="grid gap-5">
      <input type="hidden" name="next" value={next} />
      {state.message && !state.field && (
        <p role="alert" className="rounded-md bg-neg-soft px-4 py-3 text-neg">
          {state.message}
        </p>
      )}
      <Field
        label="Full name"
        name="full_name"
        autoComplete="name"
        required
        maxLength={100}
        defaultValue={state.fullName}
        error={error("full_name")}
      />
      <Field
        label="Email"
        name="email"
        type="email"
        autoComplete="username"
        required
        defaultValue={state.email}
        error={error("email")}
      />
      <div className="grid gap-2">
        <Field
          label="Password"
          name="password"
          type="password"
          autoComplete="new-password"
          minLength={6}
          required
          error={error("password")}
        />
        {!error("password") && <p className="text-[13px] text-muted">Use 6 letters or numbers, or more.</p>}
      </div>
      <NewPin error={error("pin")} />
      <Button wide>Create account</Button>
      <p className="text-muted">
        Already have an account?{" "}
        <Link href={`/sign-in?next=${encodeURIComponent(next)}`} className="font-semibold text-accent">
          Sign in
        </Link>
      </p>
    </form>
  );
}
