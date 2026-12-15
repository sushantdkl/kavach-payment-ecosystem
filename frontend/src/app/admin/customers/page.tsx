import type { Metadata } from "next";
import { Button } from "@/components/ui/button";
import { Empty, PageTitle, Panel } from "@/components/ui/panel";
import { More, Table, TextLink } from "@/components/ui/table";
import { StateTag } from "@/components/ui/tag";
import { onDay, words } from "@/lib/format";
import { rupees } from "@/lib/money";
import { load } from "@/services/payment-api";
import type { Customer, Page } from "@/types/payment";

export const metadata: Metadata = { title: "Customers" };

export default async function CustomersPage({ searchParams }: PageProps<"/admin/customers">) {
  const { search, offset } = await searchParams;
  const wanted = typeof search === "string" ? search.slice(0, 100) : "";
  const query = new URLSearchParams({ limit: "25", search: wanted, offset: /^\d+$/.test(String(offset)) ? String(offset) : "0" });
  const { items, next } = await load<Page<Customer>>(`/v1/admin/customers?${query}`);
  return (
    <>
      <PageTitle
        action={
          <form className="flex gap-2">
            <input name="search" type="search" aria-label="Name or email" placeholder="Name or email" defaultValue={wanted} className="h-9 w-56 rounded-md border border-border bg-surface px-3 text-[13px]" />
            <Button size="small" look="quiet">
              Search
            </Button>
          </form>
        }
      >
        Customers
      </PageTitle>
      <Panel flush>
        {items.length ? (
          <Table
            label="Customers"
            rows={items}
            id={(c) => c.id}
            columns={[
              {
                name: "Customer",
                cell: (c) => (
                  <>
                    <TextLink href={`/admin/customers/${c.id}`}>{c.full_name}</TextLink>
                    <span className="block text-[13px] text-muted">{c.email}</span>
                  </>
                ),
              },
              { name: "Role", cell: (c) => words(c.role) },
              { name: "Joined", cell: (c) => <span className="whitespace-nowrap">{onDay(c.created_at)}</span> },
              { name: "State", cell: (c) => <StateTag state={c.status} /> },
              { name: "Balance, Rs.", right: true, cell: (c) => rupees(c.balance) },
            ]}
          />
        ) : (
          <Empty title="Nobody found">Try another name or email.</Empty>
        )}
        <More href={next && `?${new URLSearchParams({ ...(wanted && { search: wanted }), offset: next })}`} />
      </Panel>
    </>
  );
}
