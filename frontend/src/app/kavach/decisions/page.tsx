import type { Metadata } from "next";
import { Empty, Notice, PageTitle, Panel } from "@/components/ui/panel";
import { Filters, More } from "@/components/ui/table";
import { Decisions, nameOf, serviceName } from "@/features/kavach/parts";
import { see } from "@/services/kavach-api";
import type { Decision } from "@/types/kavach";

export const metadata: Metadata = { title: "Decisions" };

export default async function DecisionsPage({ searchParams }: PageProps<"/kavach/decisions">) {
  const { service: wanted, before } = await searchParams;
  const service = String(wanted) in serviceName ? String(wanted) : "backend-auth";
  const query = new URLSearchParams({ limit: "50", ...(/^\d+$/.test(String(before)) && { before: String(before) }) });
  const found = await see<Decision[]>(`/v1/services/${service}/decisions?${query}`);
  return (
    <>
      <PageTitle note="Kavach writes down every decision with its reasons, also when it changes nothing.">Decisions</PageTitle>
      {!found.ok ? (
        <Notice tone="warn">{found.message}</Notice>
      ) : (
        <Panel flush action={<Filters label="Service" options={Object.keys(serviceName).map((s) => [s, nameOf(s)])} current={service} href={(s) => `?service=${s}`} />}>
          {found.data.length ? <Decisions items={found.data} /> : <Empty title="No decisions yet">Kavach decides after the capacity of one pod is measured.</Empty>}
          <More href={found.data.length === 50 ? `?service=${service}&before=${found.data.at(-1)?.id}` : null} />
        </Panel>
      )}
    </>
  );
}
