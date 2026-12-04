import { splitEmphasis } from "@/lib/format";
import type { Section } from "@/lib/types";
import SortableTable from "./SortableTable";

const LONG_TABLE = 20;

export default function SectionBlock({ s }: { s: Section }) {
  return (
    <section>
      <h3>{s.title}</h3>
      {s.paragraphs.map((p, i) => (
        <p key={i}>
          {splitEmphasis(p).map((part, j) => (part.em ? <em key={j}>{part.text}</em> : <span key={j}>{part.text}</span>))}
        </p>
      ))}
      {s.table && (s.table.rows.length > LONG_TABLE ? (
        <details>
          <summary>Show the table ({s.table.rows.length} rows)</summary>
          <SortableTable table={s.table} />
        </details>
      ) : (
        <SortableTable table={s.table} />
      ))}
    </section>
  );
}
