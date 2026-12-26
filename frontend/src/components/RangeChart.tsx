import { useEffect, useRef, useState, type PointerEvent } from "react";
import { formatValue, readout, ticks } from "../lib/exploration.mjs";
import type { ReportAnswer, ReportExploration, ReportPanel } from "../types";

const LEFT = 48;
const RIGHT = 8;
const TOP = 20;
const GAP = 28;
const BOTTOM = 40;
const INK = "#17202a";

type RangeChartProps = {
  answer: ReportAnswer;
  drivers: ReportExploration["drivers"];
  onRange: (start: number, end: number) => void;
};

/** Lines over laps or metres. Dragging across the chart chooses the part to measure. */
export function RangeChart({ answer, drivers, onRange }: RangeChartProps) {
  const holder = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  const [drag, setDrag] = useState<[number, number] | null>(null);
  const [pointer, setPointer] = useState<number | null>(null);

  useEffect(() => {
    if (!holder.current) return;
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width));
    observer.observe(holder.current);
    return () => observer.disconnect();
  }, []);

  const [low, high] = answer.x_range;
  const byLap = answer.panels[0]?.unit !== "speed";
  const heights = answer.panels.length > 1 ? answer.panels.map((_, index) => [200, 96, 80, 80][index]) : [240];
  const tops = heights.map((_, index) => TOP + heights.slice(0, index).reduce((sum, value) => sum + value + GAP, 0));
  const height = TOP + heights.reduce((sum, value) => sum + value, 0) + GAP * (heights.length - 1) + BOTTOM;
  const plot = Math.max(width - LEFT - RIGHT, 1);
  const x = (value: number) => LEFT + ((value - low) / (high - low || 1)) * plot;
  const [start, end] = drag ? [Math.min(...drag), Math.max(...drag)] : [answer.view.start ?? low, answer.view.end ?? high];

  function valueAt(event: PointerEvent<SVGSVGElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    const value = low + ((event.clientX - box.left - LEFT) / plot) * (high - low);
    const bounded = Math.min(Math.max(value, low), high);
    return byLap ? Math.round(bounded) : bounded;
  }

  function finish() {
    // A tap is not a range.
    if (drag && Math.abs(x(drag[1]) - x(drag[0])) > 6) onRange(Math.min(...drag), Math.max(...drag));
    setDrag(null);
  }

  const values = pointer === null ? [] : answer.panels.map((panel) => readout(panel, pointer));

  return (
    <div>
      <div className={`flex ${answer.panels.length > 1 || answer.panels[0]?.series.length > 2 ? "min-h-10 sm:min-h-5" : "min-h-5"} flex-wrap content-start gap-x-4 text-sm tabular-nums text-ink`} aria-hidden="true">
        {pointer !== null && <span className="text-muted">{byLap ? `Lap ${pointer}` : `${Math.round(pointer)} m`}</span>}
        {(answer.panels[0]?.series ?? []).map(({ driver }, index) => {
          const point = values[0]?.find((item) => item.driver === driver);
          return (
            <span key={driver} className="inline-flex items-center gap-1.5">
              <svg width="18" height="8">
                <line x1="0" x2="18" y1="4" y2="4" strokeWidth="2.5" {...line(answer.panels[0], index, drivers)} />
              </svg>
              {answer.panels[0].series.length > 1 || answer.view.kind !== "gap" ? driver : answer.panels[0].label}
              {point && ` ${formatValue(point.value, answer.panels[0].unit)}`}
            </span>
          );
        })}
        {values[1]?.[0] && <span>{`Gap ${formatValue(values[1][0].value, "seconds")}`}</span>}
      </div>
      <div ref={holder} className="w-full">
        {width > 0 && (
          <svg
            width={width}
            height={height}
            role="img"
            aria-label={answer.title}
            className="block cursor-crosshair touch-pan-y select-none"
            onPointerDown={(event) => {
              if (event.button !== 0) return;
              event.currentTarget.setPointerCapture(event.pointerId);
              setDrag([valueAt(event), valueAt(event)]);
              setPointer(valueAt(event));
            }}
            onPointerMove={(event) => {
              const value = valueAt(event);
              setPointer(value);
              setDrag((range) => (range ? [range[0], value] : range));
            }}
            onPointerUp={finish}
            onPointerCancel={() => setDrag(null)}
            onPointerLeave={() => setPointer(null)}
          >
            {answer.periods.map(([label, from, to]) => (
              <g key={`${label}${from}`}>
                <rect x={x(Math.max(from - 0.5, low))} y={TOP} width={x(Math.min(to + 0.5, high)) - x(Math.max(from - 0.5, low))} height={heights[0]} fill="#5d6b7c" opacity="0.14" />
              </g>
            ))}
            {periodLabels(answer.periods, x).map(({ label, at }) => (
              <text key={at} x={at} y={TOP - 6} textAnchor="middle" className="fill-muted text-[12px]">
                {label}
              </text>
            ))}
            {answer.marks.map(([label, at]) => (
              <g key={label}>
                <line x1={x(at)} x2={x(at)} y1={TOP} y2={height - BOTTOM} stroke="#d8dee8" />
                <text x={x(at)} y={TOP - 6} textAnchor="middle" className="fill-muted text-[11px]">
                  {label}
                </text>
              </g>
            ))}
            {answer.panels.map((panel, index) => (
              <PanelLines
                key={panel.label}
                panel={panel}
                top={tops[index]}
                height={heights[index]}
                right={width - RIGHT}
                x={x}
                drivers={drivers}
              />
            ))}
            <rect x={x(low)} y={TOP} width={Math.max(x(start) - x(low), 0)} height={height - TOP - BOTTOM} fill="#f5f7fa" opacity="0.78" />
            <rect x={x(end)} y={TOP} width={Math.max(x(high) - x(end), 0)} height={height - TOP - BOTTOM} fill="#f5f7fa" opacity="0.78" />
            {answer.panels.slice(1).map((panel, index) => (
              <text key={panel.label} x={LEFT} y={tops[index + 1] - 8} className="fill-muted text-[12px]">
                {panel.label}
              </text>
            ))}
            {[start, end].map((edge, index) => (
              <line key={index} x1={x(edge)} x2={x(edge)} y1={TOP} y2={height - BOTTOM} stroke="#2563eb" strokeWidth="2" />
            ))}
            {pointer !== null && <line x1={x(pointer)} x2={x(pointer)} y1={TOP} y2={height - BOTTOM} stroke={INK} strokeDasharray="2 3" />}
            {ticks(low, high, Math.max(Math.floor(plot / 55), 2)).map((value) => (
              <text key={value} x={x(value)} y={height - BOTTOM + 16} textAnchor="middle" className="fill-muted text-[12px]">
                {value}
              </text>
            ))}
            <text x={LEFT + plot / 2} y={height - 5} textAnchor="middle" className="fill-muted text-[12px]">
              {answer.x_label}
            </text>
          </svg>
        )}
      </div>
    </div>
  );
}

/** Periods that touch share one label, such as VSC/SC. */
function periodLabels(periods: ReportAnswer["periods"], x: (value: number) => number) {
  const labels: { label: string; at: number }[] = [];
  for (const [label, from, to] of periods) {
    const at = x((from + to) / 2);
    const last = labels[labels.length - 1];
    if (last && at - last.at < 34) {
      if (!last.label.split("/").includes(label)) last.label += `/${label}`;
      last.at = (last.at + at) / 2;
    } else labels.push({ label, at });
  }
  return labels;
}

type PanelLinesProps = {
  panel: ReportPanel;
  top: number;
  height: number;
  right: number;
  x: (value: number) => number;
  drivers: ReportExploration["drivers"];
};

function PanelLines({ panel, top, height, right, x, drivers }: PanelLinesProps) {
  const values = panel.series.flatMap((series) => series.points.flatMap(([, value]) => (value === null ? [] : [value])));
  if (panel.unit === "seconds") values.push(0);
  const low = Math.min(...values);
  const high = Math.max(...values);
  const pad = (high - low || 1) * 0.06;
  const y = (value: number) => top + height - ((value - low + pad) / (high - low + 2 * pad)) * height;
  return (
    <g>
      {ticks(low - pad, high + pad, height > 150 ? 5 : 3).map((value) => (
        <g key={value}>
          <line x1={LEFT} x2={right} y1={y(value)} y2={y(value)} stroke={value === 0 && panel.unit === "seconds" ? "#5d6b7c" : "#e6eaf0"} />
          <text x={LEFT - 6} y={y(value) + 4} textAnchor="end" className="fill-muted text-[12px] tabular-nums">
            {panel.unit === "seconds" ? value : formatValue(value, panel.unit)}
          </text>
        </g>
      ))}
      {panel.series.map((series, index) => (
        <g key={series.driver}>
          <path d={path(series.points, x, y)} fill="none" strokeWidth="2" strokeLinejoin="round" {...line(panel, index, drivers)} />
          {panel.unit === "lap" &&
            series.points.map(([at, value]) =>
              value === null ? null : <circle key={at} cx={x(at)} cy={y(value)} r="2.5" fill={line(panel, index, drivers).stroke} />
            )}
        </g>
      ))}
    </g>
  );
}

function line(panel: ReportPanel, index: number, drivers: ReportExploration["drivers"]) {
  const color = (position: number) => drivers[panel.series[position].driver]?.color ?? INK;
  // A single line stands for a gap, and teammates share a colour.
  const repeated = panel.series.slice(0, index).some((_, position) => color(position) === color(index));
  const second = drivers[panel.series[index].driver]?.second;
  return {
    stroke: repeated || panel.unit === "seconds" ? INK : color(index),
    strokeDasharray: second && panel.series.length > 1 ? "6 3" : undefined
  };
}

function path(points: [number, number | null][], x: (value: number) => number, y: (value: number) => number) {
  let command = "M";
  let result = "";
  for (const [at, value] of points) {
    if (value === null) {
      command = "M";
      continue;
    }
    result += `${command}${x(at).toFixed(1)},${y(value).toFixed(1)}`;
    command = "L";
  }
  return result;
}
