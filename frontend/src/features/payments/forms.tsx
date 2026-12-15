"use client";

import { useActionState } from "react";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Notice } from "@/components/ui/panel";
import { useMoneyAction } from "@/hooks/use-money-action";
import { findPayment, type PayState, pay } from "./actions";

export function FindForm() {
  const [state, action] = useActionState<PayState, FormData>(findPayment, {});
  return (
    <form action={action} className="grid gap-5">
      <Field label="Payment link or reference" name="reference" autoComplete="off" spellCheck={false} required error={state.message} hint="The shop gives you this, or shows a QR code that opens the same page." />
      <Button wide>Continue</Button>
    </form>
  );
}

export function PayForm({ reference, amount }: { reference: string; amount: string }) {
  const [state, action] = useMoneyAction<PayState>(pay, {});
  return (
    <form action={action} className="grid gap-4">
      {state.message && <Notice tone="bad">{state.message}</Notice>}
      <input type="hidden" name="reference" value={reference} />
      <Button wide>{`Pay Rs. ${amount}`}</Button>
    </form>
  );
}
