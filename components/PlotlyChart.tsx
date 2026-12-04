"use client";

import { useEffect, useRef, useState } from "react";
import type { Chart } from "@/lib/types";

type PlotlyLib = {
  newPlot: (el: HTMLElement, data: unknown, layout?: unknown, config?: unknown) => Promise<unknown>;
  purge: (el: HTMLElement) => void;
};

const FONT = '-apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif';
const TEXT = "#37352f", MUTED = "#6f6e69", LINE = "#e6e5e1";

/** The figures come from Python drawn for a white page: only fonts, grid and size are set here. The title is the caption. */
function pageLayout(l: Record<string, unknown>, width: number): Record<string, unknown> {
  const axis = (a: unknown) => {
    const src = typeof a === "object" && a ? (a as Record<string, unknown>) : {};
    const t = src.title;
    const title = typeof t === "string" ? { text: t } : typeof t === "object" && t ? (t as Record<string, unknown>) : {};
    return {
      gridcolor: LINE, linecolor: LINE, zerolinecolor: "#c9c7c1", tickcolor: LINE, ...src, automargin: true,
      tickfont: { color: MUTED, size: 12 }, title: { ...title, font: { color: MUTED, size: 12 }, standoff: 8 },
    };
  };
  const margin = (l.margin && typeof l.margin === "object" ? (l.margin as Record<string, number>) : {}) as Record<string, number>;
  return {
    ...l,
    autosize: true, width: undefined, title: undefined,
    height: typeof l.height === "number" ? Math.min(l.height, width < 640 ? 320 : 420) : 360,
    paper_bgcolor: "#fff", plot_bgcolor: "#fff",
    font: { family: FONT, size: 12, color: TEXT },
    legend: { ...((l.legend as Record<string, unknown>) ?? {}), font: { color: TEXT, size: 12 }, bgcolor: "rgba(0,0,0,0)" },
    xaxis: axis(l.xaxis), yaxis: axis(l.yaxis),
    margin: { l: Math.max(margin.l ?? 0, 44), r: Math.max(margin.r ?? 0, 16), t: 40, b: Math.max(margin.b ?? 0, 40) },
    hoverlabel: { bgcolor: "#fff", bordercolor: "#c9c7c1", font: { color: TEXT, family: FONT, size: 12 } },
    colorway: ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"],
  };
}

export default function PlotlyChart({ chart }: { chart: Chart }) {
  const ref = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(false);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver((entries) => {
      if (entries.some((e) => e.isIntersecting)) {
        setVisible(true);
        io.disconnect();
      }
    }, { rootMargin: "300px" });
    io.observe(el);
    return () => io.disconnect();
  }, []);

  useEffect(() => {
    if (!visible || !ref.current) return;
    const el = ref.current;
    let cancelled = false;
    let plotly: PlotlyLib | null = null;
    const draw = async () => {
      try {
        const mod = (await import("plotly.js-dist-min")) as unknown as { default?: PlotlyLib } & PlotlyLib;
        plotly = mod.default ?? mod;
        if (cancelled) return;
        const layout = pageLayout(chart.figure.layout, el.clientWidth);
        await plotly.newPlot(el, chart.figure.data as never, layout as never, { responsive: true, displayModeBar: false, displaylogo: false });
      } catch (e) {
        console.error(chart.id, e);
        setFailed(true);
      }
    };
    draw();
    return () => {
      cancelled = true;
      if (plotly) plotly.purge(el);
    };
  }, [visible, chart]);

  return (
    <figure>
      <figcaption>{chart.title}</figcaption>
      <div ref={ref} className="plot" />
      {failed && <p className="muted">This chart could not be drawn.</p>}
    </figure>
  );
}
