import { useEffect, useRef } from "react";
import uPlot from "uplot";
import type { Channel, SeriesBuffer } from "./series";

export interface SeriesSpec {
  ch: Channel;
  label: string;
  colorVar: string;   // CSS custom property holding the stroke color
  width?: number;
}

interface Props {
  title: string;
  unit: string;
  buffer: SeriesBuffer;
  series: SeriesSpec[];
  windowS: number;
  paused: boolean;
  yRange?: [number, number];   // fixed range (e.g. full scale) or auto
}

const cssVar = (el: Element, name: string) => getComputedStyle(el).getPropertyValue(name).trim();

export default function LivePlot({ title, unit, buffer, series, windowS, paused, yRange }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const plot = useRef<uPlot | null>(null);
  const cfg = useRef({ windowS, paused });
  cfg.current = { windowS, paused };

  useEffect(() => {
    const el = host.current!;
    const axisInk = cssVar(el, "--text-secondary");
    const grid = cssVar(el, "--grid");
    const opts: uPlot.Options = {
      width: el.clientWidth,
      height: 220,
      legend: { live: true },
      cursor: { drag: { x: false, y: false } },
      scales: {
        x: { time: false },
        y: yRange ? { auto: false, range: yRange } : { auto: true },
      },
      axes: [
        { stroke: axisInk, grid: { stroke: grid, width: 1 }, ticks: { show: false },
          values: (_u, vals) => vals.map((v) => `${v.toFixed(1)} s`) },
        { stroke: axisInk, grid: { stroke: grid, width: 1 }, ticks: { show: false }, size: 56,
          label: unit, labelSize: 18 },
      ],
      series: [
        { label: "t", value: (_u, v) => (v == null ? "–" : `${v.toFixed(2)} s`) },
        ...series.map((s) => ({
          label: s.label,
          stroke: cssVar(el, s.colorVar),
          width: s.width ?? 1.5,
          spanGaps: false,
          points: { show: false },
          value: (_u: uPlot, v: number | null) => (v == null ? "–" : v.toFixed(unit === "°/s" ? 1 : 3)),
        })),
      ],
    };
    plot.current = new uPlot(opts, buffer.window(windowS, series.map((s) => s.ch)) as uPlot.AlignedData, el);

    let raf = 0, last = 0;
    const tick = (ts: number) => {
      raf = requestAnimationFrame(tick);
      if (cfg.current.paused || ts - last < 50) return;     // ~20 fps is plenty for 100 Hz data
      last = ts;
      plot.current?.setData(buffer.window(cfg.current.windowS, series.map((s) => s.ch)) as uPlot.AlignedData);
    };
    raf = requestAnimationFrame(tick);
    const ro = new ResizeObserver(() => plot.current?.setSize({ width: el.clientWidth, height: 220 }));
    ro.observe(el);
    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
      plot.current?.destroy();
      plot.current = null;
    };
    // series/unit are static per plot instance
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [buffer]);

  return (
    <section className="card">
      <h3>{title}</h3>
      <div ref={host} className="plot" />
    </section>
  );
}
