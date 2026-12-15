"use client";

import Link from "next/link";
import { useActionState } from "react";
import { signIn } from "@/app/actions";
import { Button } from "@/components/button";
import { Field } from "@/components/field";

export function SignInForm({ notice }: { notice?: string }) {
  const [state, action] = useActionState(signIn, {});
  const message = state.field ? undefined : (state.message ?? notice);
  return (
    <form action={action} className="grid gap-5">
      {message && (
        <p role="alert" className="rounded-md bg-neg-soft px-4 py-3 text-neg">
          {message}
        </p>
      )}
      <Field
        label="Email"
        name="email"
        type="email"
        autoComplete="username"
        required
        defaultValue={state.email}
        error={state.field === "email" ? state.message : undefined}
      />
      <Field
        label="Password"
        name="password"
        type="password"
        autoComplete="current-password"
        required
        error={state.field === "password" ? state.message : undefined}
      />
      <Button wide>Sign in</Button>
      <p className="text-muted">
        New to Kavach Pay?{" "}
        <Link href="/create-account" className="font-semibold text-accent">
          Create an account
        </Link>
      </p>
    </form>
  );
}
