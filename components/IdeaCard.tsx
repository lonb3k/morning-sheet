import Facts, { type Fact } from "./Facts";
import { fmtNum, fmtSigned } from "@/lib/format";
import type { Idea } from "@/lib/types";

export default function IdeaCard({ idea }: { idea: Idea }) {
  const s = idea.stats;
  const rows: Fact[] = [];
  if (s.expected !== null) rows.push({ label: s.labels?.expected ?? "Expected", value: fmtSigned(s.expected, 2), note: s.expected_unit });
  if (s.hit !== null && s.hit !== undefined) {
    rows.push({ label: s.labels?.hit ?? "Hit ratio", value: `${fmtNum(s.hit, 0)}%`, note: s.labels?.hit_unit ?? "share of winners" });
  }
  if (s.worst !== null) {
    rows.push({ label: s.labels?.worst ?? "Worst case", value: fmtSigned(s.worst, 1), note: [s.worst_unit, s.worst_date].filter(Boolean).join(", ") });
  }
  rows.push({ label: s.labels?.sample ?? "Sample", value: s.n.toLocaleString("en-US"), note: (s.sample ?? "observations").replace(new RegExp(`^${s.n} `), "") });
  return (
    <article>
      <h3>{idea.rank}. {idea.title}</h3>
      <p>{idea.thesis}</p>
      <p className="muted">
        When: {idea.condition}.<br />
        With: {idea.instrument}.
      </p>
      <Facts rows={rows} />
      {s.unconditional && <p className="muted">For comparison, {s.unconditional}.</p>}
    </article>
  );
}
