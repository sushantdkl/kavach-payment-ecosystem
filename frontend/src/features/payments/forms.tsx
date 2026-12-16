"use client";

import { useActionState } from "react";
import { Pin } from "@/features/auth/pin";
import { rupees } from "@/lib/money";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Notice } from "@/components/ui/panel";

import { findPayment, type PayState, pay } from "./actions";

export function FindForm() {
  const [state, action] = useActionState<PayState, FormData>(findPayment, {});
  return (
    <form action={action} className="grid gap-5">
      <Field
        label="Payment link, ID or reference"
        name="reference"
        autoComplete="off"
        spellCheck={false}
        required
        error={state.message}
        hint="Paste a Kavach link or enter a KP, KM or pay_ identifier."
      />
      <Button wide>Continue</Button>
    </form>
  );
}

export function PayForm({ reference, amount, token }: { reference: string; amount: number; token: string }) {
  const [state, action] = useActionState<PayState, FormData>(pay, {});
  return (
    <form action={action} className="grid gap-4">
      {state.message && <Notice tone="bad">{state.message}</Notice>}
      <Pin label="Payment MPIN" />
      <input type="hidden" name="review" value={token} />
      <input type="hidden" name="amount" value={amount} />
      <input type="hidden" name="reference" value={reference} />
      <Button wide>{`Pay Rs. ${rupees(amount)}`}</Button>
    </form>
  );
}
