import type { Metadata } from "next";
import { notFound } from "next/navigation";
import QRCode from "qrcode";
import { Copy } from "@/components/shared/copy";
import { Details, Notice, PageTitle, Panel } from "@/components/ui/panel";
import { StateTag } from "@/components/ui/tag";
import { config } from "@/config/server";
import { CancelForm, RefundForm } from "@/features/merchants/forms";
import { onDayAtTime } from "@/lib/format";
import { rupees } from "@/lib/money";
import { call } from "@/services/payment-api";
import type { Payment, Refund } from "@/types/payment";

export const metadata: Metadata = { title: "Payment" };

export default async function PaymentPage({ params, searchParams }: PageProps<"/merchant/payments/[reference]">) {
  const [{ reference }, { refunded }] = await Promise.all([params, searchParams]);
  const result = await call<Payment & { refunds: Refund[] }>(`/v1/merchant/payments/${encodeURIComponent(reference)}`);
  if (!result.ok) {
    if ([403, 404, 422].includes(result.problem.status)) notFound();
    throw new Error(result.problem.message);
  }
  const p = result.data;
  const link = `${config.publicUrl}/pay/${p.reference}`;
  const left = p.amount - p.refunded;
  const code = p.state === "created" ? await QRCode.toString(link, { type: "svg", margin: 0, errorCorrectionLevel: "M" }) : "";
  return (
    <>
      <PageTitle note={p.description}>Rs. {rupees(p.amount)}</PageTitle>
      {refunded && (
        <div className="mb-6">
          <Notice tone="good">The refund was sent to the customer.</Notice>
        </div>
      )}
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <Panel title="Details" action={<StateTag state={p.state} />}>
          <Details
            rows={[
              ["Reference", <span key="r" className="font-mono text-[13px] break-all">{p.reference}</span>],
              ["Order number", p.order_ref || "–"],
              ["Customer", p.payer ?? "–"],
              ["Created", onDayAtTime(p.created_at)],
              p.completed_at ? ["Paid", onDayAtTime(p.completed_at)] : ["Open until", onDayAtTime(p.expires_at)],
              ["Returned", `Rs. ${rupees(p.refunded)}`],
            ]}
          />
          {p.state === "created" && (
            <div className="mt-6">
              <CancelForm reference={p.reference} />
            </div>
          )}
        </Panel>
        <div className="grid gap-6">
          {p.state === "created" && (
            <Panel title="Let the customer scan this">
              <div role="img" aria-label="QR code of the payment link" className="mx-auto max-w-[240px]" dangerouslySetInnerHTML={{ __html: code }} />
              <div className="mt-6 flex items-center gap-3">
                <code className="min-w-0 flex-1 font-mono text-[13px] break-all">{link}</code>
                <Copy text={link} label="Copy link" />
              </div>
            </Panel>
          )}
          {p.refunds.length > 0 && (
            <Panel title="Refunds">
              <Details rows={p.refunds.map((r) => [onDayAtTime(r.created_at) + (r.reason && ` · ${r.reason}`), `Rs. ${rupees(r.amount)}`])} />
            </Panel>
          )}
          {p.state === "completed" && left > 0 && (
            <Panel title="Return money">
              <RefundForm reference={p.reference} left={rupees(left)} />
            </Panel>
          )}
        </div>
      </div>
    </>
  );
}
