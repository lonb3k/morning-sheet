import type { Metadata } from "next";
import { notFound } from "next/navigation";
import Facts from "@/components/Facts";
import HedgeCalculator from "@/components/HedgeCalculator";
import IdeaCard from "@/components/IdeaCard";
import PlotlyChart from "@/components/PlotlyChart";
import SectionBlock from "@/components/SectionBlock";
import { fmtDay, fmtValue } from "@/lib/format";
import { PROJECTS, projectFor } from "@/lib/projects";
import { loadSheet } from "@/lib/sheets";
import { TERMS } from "@/lib/terms";

export const revalidate = 1800;
export const dynamicParams = false;

export function generateStaticParams() {
  return PROJECTS.map((p) => ({ slug: p.slug }));
}

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params;
  const p = projectFor(slug);
  return { title: p?.name, description: p?.short };
}

export default async function SheetPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const project = projectFor(slug);
  if (!project) notFound();
  const sheet = await loadSheet(slug).catch(() => null);
  if (!sheet) {
    return (
      <>
        <h1>{project.name}</h1>
        <p>This sheet is unavailable right now. Please try again later.</p>
      </>
    );
  }
  const app = sheet.links.streamlit.startsWith("http") ? sheet.links.streamlit : project.app;
  const ideas = sheet.ideas_title ?? "Trade ideas, ranked";
  const contents = [
    ["numbers", "Key numbers"],
    ...(sheet.calculator ? [["calculator", "Price a hedge"]] : []),
    ["read", "Analysis"],
    ...(sheet.ideas.length ? [["ideas", ideas.split(",")[0]]] : []),
    ...(sheet.charts.length ? [["charts", "Charts"]] : []),
    ["notes", "Notes"],
  ];
  return (
    <>
      <h1>{project.name}</h1>
      <p>{project.short}</p>
      <p className="muted">
        Updated {fmtDay(sheet.as_of)} · <a href={sheet.links.repo}>Code and data</a>
        {app && <> · <a href={app}>Interactive version</a></>}
      </p>

      <h2 id="summary">Summary</h2>
      <p>{sheet.headline}</p>
      <p className="muted">
        On this page:{" "}
        {contents.map(([id, label], i) => (
          <span key={id}>{i > 0 && ", "}<a href={`#${id}`}>{label}</a></span>
        ))}
      </p>

      <h2 id="numbers">Key numbers</h2>
      <Facts rows={sheet.tiles.map((t) => ({ label: t.label, value: fmtValue(t.value, t.unit), note: t.sub }))} />
      <details>
        <summary>What the terms mean</summary>
        <ul>
          {TERMS[project.slug].map(([term, meaning]) => (
            <li key={term}><b>{term}</b>: {meaning}</li>
          ))}
        </ul>
      </details>

      {sheet.calculator && <HedgeCalculator calc={sheet.calculator} />}

      <h2 id="read">Analysis</h2>
      {sheet.sections.map((s, i) => (
        <SectionBlock key={i} s={s} />
      ))}

      {sheet.ideas.length > 0 && <h2 id="ideas">{ideas}</h2>}
      {sheet.ideas.map((idea) => (
        <IdeaCard key={idea.rank} idea={idea} />
      ))}

      {sheet.charts.length > 0 && <h2 id="charts">Charts</h2>}
      {sheet.charts.map((c) => (
        <PlotlyChart key={c.id} chart={c} />
      ))}

      <h2 id="notes">Notes</h2>
      <p>{sheet.method}</p>
      <ul>
        {sheet.caveats.map((c, i) => (
          <li key={i}>{c}</li>
        ))}
        {"refresh" in project && <li>This page is {project.refresh}.</li>}
        {sheet.warnings.length > 0 && <li>Build warnings: {sheet.warnings.join("; ")}</li>}
      </ul>
    </>
  );
}
