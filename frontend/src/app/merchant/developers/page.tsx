import type { Metadata } from "next";
import { Button } from "@/components/ui/button";
import { Empty, PageTitle, Panel } from "@/components/ui/panel";
import { Table } from "@/components/ui/table";
import { Tag, type Tone } from "@/components/ui/tag";
import { removeWebhook, revokeKey } from "@/features/merchants/actions";
import { KeyForm, WebhookForm } from "@/features/merchants/forms";
import { currentShop } from "@/features/merchants/shop";
import { onDay, onDayAtTime, words } from "@/lib/format";
import { load } from "@/services/payment-api";
import type { ApiKey, Webhooks } from "@/types/payment";

export const metadata: Metadata = { title: "Developers" };

const tone: Record<string, Tone> = { delivered: "good", failed: "bad", waiting: "warn", pending: "warn" };

export default async function DevelopersPage() {
  await currentShop();
  const [keys, hooks] = await Promise.all([load<ApiKey[]>("/v1/merchant/keys"), load<Webhooks>("/v1/merchant/webhooks")]);
  return (
    <>
      <PageTitle note="Let your own system create payments, and hear about them when they are paid.">Developers</PageTitle>
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <Panel title="API keys">
          <ul className="mb-6">
            {keys.map((k) => (
              <li key={k.id} className="flex items-center justify-between gap-4 border-b border-border py-3.5">
                <div className="min-w-0">
                  <p className="truncate font-semibold">{k.name}</p>
                  <p className="text-[13px] text-muted">
                    <span className="font-mono">{k.start}…</span> · {onDay(k.created_at)}
                  </p>
                </div>
                <form action={revokeKey}>
                  <input type="hidden" name="id" value={k.id} />
                  <Button look="danger" size="small">
                    Revoke
                  </Button>
                </form>
              </li>
            ))}
          </ul>
          <KeyForm />
        </Panel>
        <Panel title="Webhooks">
          <ul className="mb-6">
            {hooks.webhooks.map((w) => (
              <li key={w.id} className="flex items-center justify-between gap-4 border-b border-border py-3.5">
                <span className="min-w-0 font-mono text-[13px] break-all">{w.url}</span>
                <form action={removeWebhook}>
                  <input type="hidden" name="id" value={w.id} />
                  <Button look="danger" size="small">
                    Remove
                  </Button>
                </form>
              </li>
            ))}
          </ul>
          <WebhookForm />
        </Panel>
        <div className="lg:col-span-2">
          <Panel title="Recent deliveries" flush>
            {hooks.deliveries.length ? (
              <Table
                label="Webhook deliveries"
                rows={hooks.deliveries}
                id={(d) => d.id}
                columns={[
                  { name: "Event", cell: (d) => <span className="font-mono text-[13px]">{d.topic}</span> },
                  { name: "Address", cell: (d) => <span className="font-mono text-[13px] break-all">{d.url}</span> },
                  { name: "Created", cell: (d) => <span className="whitespace-nowrap">{onDayAtTime(d.created_at)}</span> },
                  { name: "State", cell: (d) => <Tag tone={tone[d.state] ?? "quiet"}>{words(d.state)}</Tag> },
                  { name: "Last answer", cell: (d) => d.last_result ?? "–" },
                  { name: "Attempts", right: true, cell: (d) => d.attempts },
                ]}
              />
            ) : (
              <Empty title="No deliveries yet">Events appear here after a payment is made.</Empty>
            )}
          </Panel>
        </div>
      </div>
    </>
  );
}
