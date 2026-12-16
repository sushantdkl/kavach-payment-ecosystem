"use client";

import { useActionState } from "react";
import { Button } from "@/components/ui/button";
import { Field, Select } from "@/components/ui/field";
import { Notice } from "@/components/ui/panel";
import type { Service } from "@/types/kavach";
import { changeSettings, fixPods, type OperateState, rollBack, train } from "./actions";

const Answer = ({ state }: { state: OperateState }) =>
  state.message ? (
    <Notice tone="bad">{state.message}</Notice>
  ) : state.done ? (
    <Notice tone="good">{state.done}</Notice>
  ) : null;

export function SettingsForm({ service }: { service: Service }) {
  const [state, action] = useActionState(changeSettings, {});
  const headroom = service.headroom === null ? "adaptive" : String(service.headroom);
  return (
    <form action={action} className="grid gap-5">
      <Answer state={state} />
      <input type="hidden" name="service" value={service.name} />
      <Select label="Mode" name="mode" defaultValue={service.mode}>
        <option value="off">Off: no decisions</option>
        <option value="shadow">Shadow: decides, changes nothing</option>
        <option value="active">Active: changes the number of pods</option>
      </Select>
      <Select label="Headroom" name="headroom" defaultValue={headroom}>
        <option value="adaptive">Adaptive: from its own recent errors</option>
        {[...new Set(["0", "0.05", "0.1", "0.2", ...(headroom === "adaptive" ? [] : [headroom])])].map((h) => (
          <option key={h} value={h}>
            {Math.round(Number(h) * 100)}%
          </option>
        ))}
      </Select>
      <div className="grid grid-cols-2 gap-4">
        <Field
          label="Fewest pods"
          name="smallest"
          type="number"
          min={1}
          max={50}
          required
          defaultValue={service.smallest}
        />
        <Field
          label="Most pods"
          name="largest"
          type="number"
          min={1}
          max={50}
          required
          defaultValue={service.largest}
        />
      </div>
      <label className="flex items-start gap-3">
        <input
          type="checkbox"
          name="anomaly_guard"
          defaultChecked={service.anomaly_guard}
          className="mt-1 size-4 accent-ink"
        />
        <span>Add pods in smaller steps while the workload looks unusual</span>
      </label>
      <div>
        <Button confirm="Apply these scaling settings?">Save settings</Button>
      </div>
    </form>
  );
}

export function FixForm({ service }: { service: Service }) {
  const [state, action] = useActionState(fixPods, {});
  return (
    <form action={action} className="grid gap-5">
      <Answer state={state} />
      <input type="hidden" name="service" value={service.name} />
      <div className="grid grid-cols-2 gap-4">
        <Field
          label="Pods"
          name="manual"
          type="number"
          min={0}
          max={service.largest}
          required
          defaultValue={service.manual ?? 0}
          hint="0: Kavach decides."
        />
        <Field label="Minutes" name="minutes" type="number" min={1} max={240} required defaultValue={30} />
      </div>
      <div>
        <Button confirm="Override automatic scaling?" look="quiet">
          Fix the number
        </Button>
      </div>
    </form>
  );
}

export function ModelButtons({ service }: { service: string }) {
  const [asked, ask] = useActionState(train, {});
  const [back, undo] = useActionState(rollBack, {});
  return (
    <div className="grid gap-3">
      <div className="flex flex-wrap gap-2">
        <form action={ask}>
          <input type="hidden" name="service" value={service} />
          <Button look="quiet" size="small">
            Train now
          </Button>
        </form>
        <form action={undo}>
          <input type="hidden" name="service" value={service} />
          <input type="hidden" name="kind" value="forecast" />
          <Button look="danger" size="small">
            Roll back the forecast model
          </Button>
        </form>
      </div>
      <Answer state={asked} />
      <Answer state={back} />
    </div>
  );
}
