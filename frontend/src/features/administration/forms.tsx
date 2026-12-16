"use client";

import { useActionState } from "react";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/field";
import { Notice } from "@/components/ui/panel";
import { words } from "@/lib/format";
import type { MerchantStatus, Role } from "@/types/payment";
import { decideMerchant, reconcile, setFrozen, setRole } from "./actions";

const Problem = ({ message }: { message?: string }) => (message ? <Notice tone="bad">{message}</Notice> : null);

export function FreezeForm({ id, frozen }: { id: string; frozen: boolean }) {
  const [state, action] = useActionState(setFrozen, {});
  return (
    <form action={action} className="grid gap-3">
      <Problem message={state.message} />
      <input type="hidden" name="id" value={id} />
      <p className="text-muted">
        {frozen
          ? "This person cannot sign in or pay."
          : "Freezing signs the person out everywhere and blocks sign-in and payments."}
      </p>
      <div>
        <Button look={frozen ? "quiet" : "danger"} name="frozen" value={frozen ? "0" : "1"}>
          {frozen ? "Unfreeze account" : "Freeze account"}
        </Button>
      </div>
    </form>
  );
}

const roles: Role[] = ["customer", "viewer", "operator", "finance", "administrator"];

export function RoleForm({ id, role }: { id: string; role: Role }) {
  const [state, action] = useActionState(setRole, {});
  return (
    <form action={action} className="grid gap-4" key={role}>
      <Problem message={state.message} />
      <input type="hidden" name="id" value={id} />
      <Select label="Role" name="role" defaultValue={role}>
        {roles.map((r) => (
          <option key={r} value={r}>
            {words(r)}
          </option>
        ))}
      </Select>
      <div>
        <Button look="quiet" confirm="Change this account’s permissions?">
          Change role
        </Button>
      </div>
    </form>
  );
}

const steps: Record<MerchantStatus, [MerchantStatus, string][]> = {
  pending: [
    ["approved", "Approve"],
    ["declined", "Decline"],
  ],
  approved: [["suspended", "Suspend"]],
  suspended: [["approved", "Approve again"]],
  declined: [["approved", "Approve"]],
};

export function MerchantForm({ id, status }: { id: string; status: MerchantStatus }) {
  const [state, action] = useActionState(decideMerchant, {});
  return (
    <form action={action} className="flex flex-wrap justify-end gap-2">
      <input type="hidden" name="id" value={id} />
      {steps[status].map(([next, label]) => (
        <Button
          confirm={label + " this shop?"}
          key={next}
          name="status"
          value={next}
          size="small"
          look={next === "approved" ? "quiet" : "danger"}
        >
          {label}
        </Button>
      ))}
      {state.message && (
        <p role="alert" className="w-full text-[13px] text-neg">
          {state.message}
        </p>
      )}
    </form>
  );
}

export function ReconcileForm() {
  const [state, action] = useActionState(reconcile, {});
  return (
    <form action={action} className="grid gap-3">
      <Button>Check the ledger now</Button>
      <Problem message={state.message} />
    </form>
  );
}
