import Link from "next/link";
import { fmtDay } from "@/lib/format";
import { PROJECTS } from "@/lib/projects";
import { loadAll } from "@/lib/sheets";

export const revalidate = 1800;

export default async function Home() {
  const sheets = await loadAll();
  return (
    <>
      <h1>Morning sheets</h1>
      <p>
        Six short market notes. Each one takes the latest public data, runs a research project on it and writes up the result.
        The numbers and the text update automatically. The track record shows what their trade ideas would have earned.
      </p>
      <ul className="index">
        {PROJECTS.map((p) => {
          const sheet = sheets.find((s) => s.slug === p.slug)?.sheet;
          return (
            <li key={p.slug}>
              <Link href={`/${p.slug}`}>{p.name}</Link>
              <p>{p.short}</p>
              <p className="muted">{sheet ? `Updated ${fmtDay(sheet.as_of)}` : "Unavailable right now"}</p>
            </li>
          );
        })}
      </ul>
    </>
  );
}
