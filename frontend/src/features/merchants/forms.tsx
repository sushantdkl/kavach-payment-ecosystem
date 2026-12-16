"use client";

import { useActionState } from "react";
import { Copy } from "@/components/shared/copy";
import { Button } from "@/components/ui/button";
import { Field, Select } from "@/components/ui/field";
import { Notice } from "@/components/ui/panel";
import { useMoneyAction } from "@/hooks/use-money-action";
import { addKey, addWebhook, askPayment, cancelPayment, openShop, refund, type ShopState } from "./actions";

const start: ShopState = {};

function General({ state, fields }: { state: ShopState; fields: string[] }) {
  if (!state.message || fields.includes(state.field ?? "")) return null;
  return <Notice tone="bad">{state.message}</Notice>;
}
const error = (state: ShopState, field: string) => (state.field === field ? state.message : undefined);

export function OpenShopForm() {
  const [state, action] = useActionState(openShop, start);
  return (
    <form action={action} className="grid gap-5">
      <General state={state} fields={["name", "category"]} />
      <Field
        label="Name of the shop"
        name="name"
        required
        maxLength={80}
        defaultValue={state.values?.name}
        error={error(state, "name")}
      />
      <Field
        label="What you sell"
        name="category"
        required
        maxLength={40}
        defaultValue={state.values?.category}
        error={error(state, "category")}
        hint="For example groceries, books or repairs."
      />
      <Button wide>Send for review</Button>
    </form>
  );
}

export function AskPaymentForm() {
  const [state, action] = useMoneyAction(askPayment, start);
  return (
    <form action={action} className="grid gap-5">
      <General state={state} fields={["amount", "description", "order_ref"]} />
      <Field
        label="Amount in rupees"
        name="amount"
        inputMode="decimal"
        autoComplete="off"
        required
        defaultValue={state.values?.amount}
        error={error(state, "amount")}
      />
      <Field
        label="What it is for"
        name="description"
        required
        maxLength={140}
        defaultValue={state.values?.description}
        error={error(state, "description")}
        hint="The customer sees this."
      />
      <Field
        label="Your order number (optional)"
        name="order_ref"
        maxLength={64}
        defaultValue={state.values?.order_ref}
        error={error(state, "order_ref")}
      />
      <Select label="Open for" name="expires" defaultValue={state.values?.expires ?? "60"}>
        <option value="15">15 minutes</option>
        <option value="60">1 hour</option>
        <option value="1440">1 day</option>
        <option value="10080">7 days</option>
      </Select>
      <Button wide>Create payment link</Button>
    </form>
  );
}

export function CancelForm({ reference }: { reference: string }) {
  const [state, action] = useActionState(cancelPayment, start);
  return (
    <form action={action} className="grid gap-3">
      {state.message && <Notice tone="bad">{state.message}</Notice>}
      <input type="hidden" name="reference" value={reference} />
      <div>
        <Button confirm="Cancel this payment request?" look="quiet">
          Cancel this request
        </Button>
      </div>
    </form>
  );
}

export function RefundForm({ reference, left }: { reference: string; left: string }) {
  const [state, action] = useMoneyAction(refund, start);
  return (
    <form action={action} className="grid gap-5">
      <General state={state} fields={["amount", "reason"]} />
      <input type="hidden" name="reference" value={reference} />
      <Field
        label="Amount in rupees"
        name="amount"
        inputMode="decimal"
        autoComplete="off"
        required
        defaultValue={state.values?.amount}
        error={error(state, "amount")}
        hint={`Up to Rs. ${left} can be returned.`}
      />
      <Field
        label="Reason (optional)"
        name="reason"
        maxLength={140}
        defaultValue={state.values?.reason}
        error={error(state, "reason")}
      />
      <div>
        <Button confirm="Send this refund to the original payer?">Refund the customer</Button>
      </div>
    </form>
  );
}

function Once({ secret, what }: { secret: string; what: string }) {
  return (
    <Notice tone="warn">
      <p className="font-semibold">Copy {what} now. It is not shown again.</p>
      <div className="mt-2 flex items-center gap-3">
        <code className="min-w-0 font-mono text-[13px] break-all text-text">{secret}</code>
        <Copy text={secret} />
      </div>
    </Notice>
  );
}

export function KeyForm() {
  const [state, action] = useActionState(addKey, start);
  return (
    <form action={action} className="grid gap-4">
      {state.secret && <Once secret={state.secret} what="this key" />}
      <Field
        label="Name of the key"
        name="name"
        required
        maxLength={60}
        autoComplete="off"
        error={state.message}
        hint="For example the system that will use it."
      />
      <div>
        <Button look="quiet">Create key</Button>
      </div>
    </form>
  );
}

export function WebhookForm() {
  const [state, action] = useActionState(addWebhook, start);
  return (
    <form action={action} className="grid gap-4">
      {state.secret && <Once secret={state.secret} what="this signing secret" />}
      <Field
        label="Address that receives events"
        name="url"
        type="url"
        required
        maxLength={300}
        autoComplete="off"
        placeholder="https://"
        error={state.message}
      />
      <div>
        <Button look="quiet">Add address</Button>
      </div>
    </form>
  );
}
