import { ClusterEvents } from "@/features/kavach/cluster-events";
import { Live } from "@/features/kavach/live";
import type { Metadata } from "next";
import { Empty, Notice, PageTitle, Panel } from "@/components/ui/panel";
import { Table } from "@/components/ui/table";
import { nameOf } from "@/features/kavach/parts";
import { details, onDayAtTime, words } from "@/lib/format";
import { see } from "@/services/kavach-api";
import type { Happening } from "@/types/kavach";

export const metadata: Metadata = { title: "Changes" };

export default async function EventsPage() {
  const found = await see<Happening[]>("/v1/events?limit=100");
  return (
    <>
      <PageTitle note="Who or what changed Kavach itself: settings, models and trainings.">Changes</PageTitle>
      <Live seconds={15} controls />
      <div className="mb-6">
        <ClusterEvents />
      </div>
      {!found.ok ? (
        <Notice tone="warn">{found.message}</Notice>
      ) : (
        <Panel flush>
          {found.data.length ? (
            <Table
              label="Changes"
              rows={found.data}
              id={(e) => e.id}
              columns={[
                { name: "When", cell: (e) => <span className="whitespace-nowrap">{onDayAtTime(e.at)}</span> },
                {
                  name: "Who",
                  cell: (e) =>
                    /^[0-9a-f-]{36}$/.test(e.actor) ? (
                      <span className="font-mono text-[12px]">{e.actor}</span>
                    ) : (
                      words(e.actor)
                    ),
                },
                { name: "What", cell: (e) => <span className="font-semibold">{words(e.action)}</span> },
                { name: "Service", cell: (e) => (e.service ? nameOf(e.service) : "–") },
                { name: "Details", cell: (e) => <span className="text-[13px] break-words">{details(e.detail)}</span> },
              ]}
            />
          ) : (
            <Empty title="Nothing was changed yet" />
          )}
        </Panel>
      )}
    </>
  );
}
