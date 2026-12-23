"use client";

import { useEffect, useId, useRef, useState } from "react";
import { atSecond, figure } from "@/lib/format";

export type Series = { name: string; values: (number | null)[]; stepped?: boolean };
type Props = {
  title: string;
  unit: string;
  times: string[];
  series: Series[]; // at most two, so that each has a colour of its own
  limit?: { name: string; value: number };
  whole?: boolean; // things that cannot be halved, such as pods
  shaded?: { name: string; values: boolean[] };
  about?: string; // what the measurement means and where it comes from
};

const colours = ["var(--color-series-1)", "var(--color-series-2)"];
const SMALL = 220;
const LARGE = 380;
const PAD = { top: 12, right: 12, bottom: 26, left: 46 };

/** 1, 2 or 5 times a power of ten, so that the axis shows clean numbers. */
function step(most: number, whole?: boolean): number {
  const raw = whole ? Math.max(most / 4, 1) : most / 4;
  const power = 10 ** Math.floor(Math.log10(raw));
  return [1, 2, 5, 10].map((m) => m * power).find((s) => s >= raw) ?? raw;
}

export function Chart({ title, unit, times, series, limit, shaded, whole, about }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  const [at, setAt] = useState<number | null>(null);
  const [large, setLarge] = useState(false);
  const HEIGHT = large ? LARGE : SMALL;
  const id = useId();

  useEffect(() => {
    const element = box.current;
    if (!element) return;
    const watcher = new ResizeObserver(([entry]) => setWidth(entry?.contentRect.width ?? 0));
    watcher.observe(element);
    return () => watcher.disconnect();
  }, []);

  const stamps = times.map((t) => Date.parse(t));
  const moment = (i: number) => stamps[i] ?? 0;
  const [first, last] = [moment(0), stamps.at(-1) ?? 0];
  const most = Math.max(...series.flatMap((s) => s.values.map((v) => v ?? 0)), limit?.value ?? 0, 1e-9);
  const tick = step(most === 1e-9 ? 1 : most, whole);
  const top = Math.ceil((most * 1.04) / tick) * tick;
  const x = (t: number) => PAD.left + ((t - first) / Math.max(last - first, 1)) * (width - PAD.left - PAD.right);
  const y = (v: number) => HEIGHT - PAD.bottom - (v / top) * (HEIGHT - PAD.top - PAD.bottom);
  const steps = stamps
    .slice(1)
    .map((t, i) => t - moment(i))
    .sort((a, b) => a - b);
  const usual = steps[Math.floor(steps.length / 2)] ?? 0;

  // A line stops where nothing was measured. It never bridges a gap.
  const path = (s: Series) => {
    let text = "";
    let pen = false;
    s.values.forEach((v, i) => {
      if (v === null) {
        pen = false;
        return;
      }
      if (i && moment(i) - moment(i - 1) > usual * 2.5) pen = false;
      const px = x(moment(i)).toFixed(1);
      text += pen
        ? s.stepped
          ? `H${px}V${y(v).toFixed(1)}`
          : `L${px},${y(v).toFixed(1)}`
        : `M${px},${y(v).toFixed(1)}`;
      pen = true;
    });
    return text;
  };

  // Neighbouring moments form one area.
  const areas: [number, number][] = [];
  shaded?.values.forEach((on, i) => {
    if (!on) return;
    const before = areas.at(-1);
    if (before && before[1] === i - 1) before[1] = i;
    else areas.push([i, i]);
  });

  const nearest = (px: number) => {
    let best = 0;
    stamps.forEach((t, i) => {
      if (Math.abs(x(t) - px) < Math.abs(x(moment(best)) - px)) best = i;
    });
    return best;
  };
  const chosen = at === null ? null : Math.min(at, times.length - 1);
  const labels = width > 520 ? 5 : 3;
  const measured = times.length > 1 && series.some((s) => s.values.some((v) => v !== null));

  return (
    <figure className={large ? "min-w-0 lg:col-span-2" : "min-w-0"} aria-labelledby={id}>
      <figcaption className="mb-3 flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
        <span id={id}>
          <span className="font-semibold">{title}</span> <span className="text-[13px] text-muted">{unit}</span>
        </span>
        <button
          type="button"
          onClick={() => setLarge(!large)}
          aria-pressed={large}
          className="order-last text-[13px] text-muted underline-offset-2 hover:text-text hover:underline focus-visible:underline"
        >
          {large ? "Reduce" : "Enlarge"}
          <span className="sr-only"> {title}</span>
        </button>
        {about && <span className="w-full text-[13px] leading-snug text-muted">{about}</span>}
        {(series.length > 1 || shaded?.values.some(Boolean)) && (
          <span className="flex flex-wrap gap-4 text-[13px] text-muted">
            {series.length > 1 &&
              series.map((s, i) => (
                <span key={s.name} className="flex items-center gap-1.5">
                  <span aria-hidden="true" className="h-0.5 w-4 rounded-full" style={{ background: colours[i] }} />
                  {s.name}
                </span>
              ))}
            {shaded?.values.some(Boolean) && (
              <span className="flex items-center gap-1.5">
                <span aria-hidden="true" className="size-3 bg-warn-soft" />
                {shaded.name}
              </span>
            )}
          </span>
        )}
      </figcaption>
      <div ref={box} className="relative" style={{ height: HEIGHT }}>
        {!measured && (
          <p className="grid h-full place-items-center rounded-md bg-bg text-[13px] text-muted">
            Nothing measured in this time
          </p>
        )}
        {width > 0 && measured && (
          <svg
            width={width}
            height={HEIGHT}
            role="img"
            aria-labelledby={id}
            tabIndex={0}
            className="touch-pan-y overflow-visible"
            onPointerMove={(e) => setAt(nearest(e.clientX - e.currentTarget.getBoundingClientRect().left))}
            onPointerLeave={() => setAt(null)}
            onFocus={() => setAt(times.length - 1)}
            onBlur={() => setAt(null)}
            onKeyDown={(e) => {
              const move = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
              if (!move) return;
              e.preventDefault();
              setAt(Math.min(Math.max((at ?? times.length - 1) + move, 0), times.length - 1));
            }}
          >
            {areas.map(([from, to]) => (
              <rect
                key={from}
                x={x(moment(from))}
                width={Math.max(x(moment(to)) - x(moment(from)), 1)}
                y={PAD.top}
                height={HEIGHT - PAD.top - PAD.bottom}
                fill="var(--color-warn-soft)"
              />
            ))}
            {Array.from({ length: Math.round(top / tick) + 1 }, (_, i) => i * tick).map((v) => (
              <g key={v}>
                <line x1={PAD.left} x2={width - PAD.right} y1={y(v)} y2={y(v)} stroke="var(--color-border)" />
                <text x={PAD.left - 8} y={y(v) + 4} textAnchor="end" className="fill-muted text-[12px] tabular-nums">
                  {Number(v.toPrecision(6)).toLocaleString("en-IN")}
                </text>
              </g>
            ))}
            {Array.from({ length: labels }, (_, i) => first + ((last - first) * i) / (labels - 1)).map((t, i) => (
              <text
                key={t}
                x={x(t)}
                y={HEIGHT - 6}
                textAnchor={i === 0 ? "start" : i === labels - 1 ? "end" : "middle"}
                className="fill-muted text-[12px] tabular-nums"
              >
                {atSecond(new Date(t).toISOString())}
              </text>
            ))}
            {limit && (
              <g>
                <line
                  x1={PAD.left}
                  x2={width - PAD.right}
                  y1={y(limit.value)}
                  y2={y(limit.value)}
                  stroke="var(--color-muted)"
                  strokeWidth="1.5"
                  strokeDasharray="6 4"
                />
                <text x={width - PAD.right} y={y(limit.value) - 6} textAnchor="end" className="fill-muted text-[12px]">
                  {limit.name} {figure(limit.value)}
                </text>
              </g>
            )}
            {series.map((s, i) => (
              <path
                key={s.name}
                d={path(s)}
                fill="none"
                stroke={colours[i]}
                strokeDasharray={i ? "6 3" : undefined}
                strokeWidth="2"
                strokeLinejoin="round"
                strokeLinecap="round"
              />
            ))}
            {chosen !== null && (
              <g pointerEvents="none">
                <line
                  x1={x(moment(chosen))}
                  x2={x(moment(chosen))}
                  y1={PAD.top}
                  y2={HEIGHT - PAD.bottom}
                  stroke="var(--color-muted)"
                />
                {series.map((s, i) => {
                  const v = s.values[chosen];
                  return v == null ? null : (
                    <circle
                      key={s.name}
                      cx={x(moment(chosen))}
                      cy={y(v)}
                      r="4.5"
                      fill={colours[i]}
                      stroke="var(--color-surface)"
                      strokeWidth="2"
                    />
                  );
                })}
              </g>
            )}
          </svg>
        )}
        {chosen !== null && width > 0 && (
          <div
            role="status"
            className="pointer-events-none absolute top-2 z-10 rounded-md border border-border bg-surface px-3 py-2 text-[13px] whitespace-nowrap shadow-[0_4px_16px_rgb(15_19_21/0.08)]"
            style={x(moment(chosen)) > width / 2 ? { left: 4 } : { right: 4 }}
          >
            <p className="text-muted tabular-nums">{atSecond(times[chosen] ?? "")}</p>
            {series.map((s, i) => (
              <p key={s.name} className="flex items-center gap-2">
                <span aria-hidden="true" className="h-0.5 w-3 rounded-full" style={{ background: colours[i] }} />
                <span className="text-muted">{s.name}</span>
                <span className="ml-auto pl-4 font-semibold tabular-nums">{figure(s.values[chosen])}</span>
              </p>
            ))}
          </div>
        )}
      </div>
      <details className="mt-2 text-[13px]">
        <summary className="cursor-pointer text-muted">Show as a table</summary>
        <div className="mt-2 max-h-64 overflow-auto rounded-md border border-border">
          <table className="w-full tabular-nums">
            <thead>
              <tr className="sticky top-0 bg-surface text-left text-muted">
                <th className="px-3 py-2 font-normal">Time</th>
                {series.map((s) => (
                  <th key={s.name} className="px-3 py-2 text-right font-normal">
                    {s.name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {times.map((t, i) => (
                <tr key={t} className="border-t border-border">
                  <td className="px-3 py-1">{atSecond(t)}</td>
                  {series.map((s) => (
                    <td key={s.name} className="px-3 py-1 text-right">
                      {figure(s.values[i])}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </figure>
  );
}
