"use client";

import Link from "next/link";
import { useActionState } from "react";
import { createAccount } from "@/app/actions";
import { Button } from "@/components/button";
import { Field } from "@/components/field";

export function CreateAccountForm() {
  const [state, action] = useActionState(createAccount, {});
  const error = (field: string) => (state.field === field ? state.message : undefined);
  return (
    <form action={action} className="grid gap-5">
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
          required
          error={error("password")}
        />
        {!error("password") && (
          <p className="text-[13px] text-muted">
            Use 15 characters or more. A short phrase works well.
          </p>
        )}
      </div>
      <Button wide>Create account</Button>
      <p className="text-muted">
        Already have an account?{" "}
        <Link href="/sign-in" className="font-semibold text-accent">
          Sign in
        </Link>
      </p>
    </form>
  );
}
