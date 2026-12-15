"use client";

import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { useMoneyAction } from "@/hooks/use-money-action";
import { type AddState, addMoney } from "./actions";

export function AddForm({ hint }: { hint: string }) {
  const [state, action] = useMoneyAction<AddState>(addMoney, {});
  return (
    <form action={action} className="grid gap-5">
      <Field label="Amount in rupees" name="amount" inputMode="decimal" autoComplete="off" required defaultValue={state.typed} error={state.message} hint={hint} />
      <Button wide>Add money</Button>
    </form>
  );
}
