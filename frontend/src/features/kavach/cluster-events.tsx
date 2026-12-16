import { Panel, Notice, Empty } from "@/components/ui/panel";
import { Table } from "@/components/ui/table";
import { onDayAtTime } from "@/lib/format";
import { see } from "@/services/kavach-api";
type Event = { id: string; object: string; kind: string; at: string; count: number; type: string; reason: string };
export async function ClusterEvents() {
  const result = await see<Event[]>("/v1/cluster-events");
  return (
    <Panel title="Kubernetes events" flush>
      {!result.ok ? (
        <Notice tone="warn">{result.message}</Notice>
      ) : !result.data.length ? (
        <Empty title="No recent backend events" />
      ) : (
        <Table
          label="Recent workload events"
          id={(r) => r.id}
          rows={result.data}
          columns={[
            { name: "Last seen", cell: (r) => onDayAtTime(r.at) },
            { name: "Workload", cell: (r) => <span className="font-mono text-xs">{r.object}</span> },
            { name: "Type", cell: (r) => r.type },
            { name: "Reason", cell: (r) => r.reason },
            { name: "Count", right: true, cell: (r) => r.count },
          ]}
        />
      )}
    </Panel>
  );
}
