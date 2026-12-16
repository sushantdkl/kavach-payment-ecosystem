"use client";

import { useActionState } from "react";
import { Pin } from "@/features/auth/pin";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Details, Notice } from "@/components/ui/panel";

import { rupees } from "@/lib/money";
import { type Draft, review, type SendState, send } from "./actions";

export function SendForm({ to, amount }: { to?: string; amount?: string }) {
  const [state, action] = useActionState<SendState, FormData>(review, { email: to, typed: amount });
  if (state.draft) return <Confirm draft={state.draft} back={action} />;
  const error = (field: string) => (state.field === field ? state.message : undefined);
  return (
    <form action={action} className="grid gap-5">
      <Field
        label="Recipient email or payment ID"
        name="email"
        type="text"
        maxLength={254}
        autoComplete="off"
        required
        defaultValue={state.email}
        error={error("email")}
      />
      <Field
        label="Amount in rupees"
        name="amount"
        inputMode="decimal"
        autoComplete="off"
        required
        defaultValue={state.typed}
        error={error("amount")}
      />
      <Field
        label="Note (optional)"
        name="note"
        maxLength={140}
        autoComplete="off"
        defaultValue={state.note}
        hint="The other person sees this."
      />
      <Button wide>Continue</Button>
    </form>
  );
}

function Confirm({ draft, back }: { draft: Draft; back: (form: FormData) => void }) {
  const [state, action] = useActionState(send, {});
  return (
    <div className="grid gap-5">
      {state.message && <Notice tone="bad">{state.message}</Notice>}
      <h2>Review payment</h2>
      <Details
        rows={[
          ["To", draft.name],
          ["Payment ID", draft.id],
          ["Amount", `Rs. ${rupees(draft.amount)}`],
          ...(draft.note ? ([["Note", draft.note]] as [string, string][]) : []),
        ]}
      />
      <form action={action} className="grid gap-4">
        <Pin label="Payment MPIN" />
        <input type="hidden" name="review" value={draft.token} />
        <input type="hidden" name="to" value={draft.id} />
        <input type="hidden" name="paisa" value={draft.amount} />
        <input type="hidden" name="note" value={draft.note} />
        <Button wide>{`Send Rs. ${rupees(draft.amount)}`}</Button>
      </form>
      <form action={back}>
        <input type="hidden" name="email" value={draft.email} />
        <input type="hidden" name="amount" value={draft.typed} />
        <input type="hidden" name="note" value={draft.note} />
        <Button wide look="quiet" name="back" value="1">
          Change
        </Button>
      </form>
    </div>
  );
}
