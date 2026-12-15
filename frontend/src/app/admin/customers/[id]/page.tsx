import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Details, Empty, PageTitle, Panel } from "@/components/ui/panel";
import { StateTag } from "@/components/ui/tag";
import { FreezeForm, RoleForm } from "@/features/administration/forms";
import { Movements } from "@/features/transactions/movements";
import { onDay, words } from "@/lib/format";
import { rupees } from "@/lib/money";
import { currentSession } from "@/lib/session";
import { call } from "@/services/payment-api";
import type { CustomerDetails } from "@/types/payment";

export const metadata: Metadata = { title: "Customer" };

export default async function CustomerPage({ params }: PageProps<"/admin/customers/[id]">) {
  const [{ id }, me] = await Promise.all([params, currentSession()]);
  const result = await call<CustomerDetails>(`/v1/admin/customers/${encodeURIComponent(id)}`);
  if (!result.ok) {
    if ([404, 422].includes(result.problem.status)) notFound();
    throw new Error(result.problem.message);
  }
  const c = result.data;
  const other = c.id !== me.account_id;
  return (
    <>
      <PageTitle note={c.email} action={<StateTag state={c.status} />}>
        {c.full_name}
      </PageTitle>
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <div className="grid gap-6">
          <Panel title="Details">
            <Details
              rows={[
                ["Balance", `Rs. ${rupees(c.balance)}`],
                ["Role", words(c.role)],
                ["Shop", c.merchant ?? "–"],
                ["Joined", onDay(c.created_at)],
                ["Signed-in devices", c.sessions],
              ]}
            />
          </Panel>
          {other && me.permissions.includes("freeze") && (
            <Panel title="Access">
              <FreezeForm id={c.id} frozen={c.status === "frozen"} />
            </Panel>
          )}
          {other && me.permissions.includes("change_roles") && (
            <Panel title="Role">
              <RoleForm id={c.id} role={c.role} />
            </Panel>
          )}
        </div>
        <Panel title="Recent activity" flush>
          {c.transactions.length ? <Movements items={c.transactions} linked={false} /> : <Empty title="No activity yet" />}
        </Panel>
      </div>
    </>
  );
}
