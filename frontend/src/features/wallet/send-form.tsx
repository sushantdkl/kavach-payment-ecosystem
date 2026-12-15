"use client";

import { useActionState } from "react";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Details, Notice } from "@/components/ui/panel";
import { useMoneyAction } from "@/hooks/use-money-action";
import { rupees } from "@/lib/money";
import { type Draft, review, type SendState, send } from "./actions";

export function SendForm() {
  const [state, action] = useActionState<SendState, FormData>(review, {});
  if (state.draft) return <Confirm draft={state.draft} back={action} />;
  const error = (field: string) => (state.field === field ? state.message : undefined);
  return (
    <form action={action} className="grid gap-5">
      <Field label="Email of the person" name="email" type="email" autoComplete="off" required defaultValue={state.email} error={error("email")} />
      <Field label="Amount in rupees" name="amount" inputMode="decimal" autoComplete="off" required defaultValue={state.typed} error={error("amount")} />
      <Field label="Note (optional)" name="note" maxLength={140} autoComplete="off" defaultValue={state.note} hint="The other person sees this." />
      <Button wide>Continue</Button>
    </form>
  );
}

function Confirm({ draft, back }: { draft: Draft; back: (form: FormData) => void }) {
  const [state, action] = useMoneyAction<{ message?: string }>(send, {});
  return (
    <div className="grid gap-5">
      {state.message && <Notice tone="bad">{state.message}</Notice>}
      <Details
        rows={[
          ["To", draft.name],
          ["Email", draft.email],
          ["Amount", `Rs. ${rupees(draft.amount)}`],
          ...(draft.note ? ([["Note", draft.note]] as [string, string][]) : []),
        ]}
      />
      <form action={action}>
        <input type="hidden" name="email" value={draft.email} />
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
