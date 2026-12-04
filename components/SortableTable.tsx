"use client";

import { useMemo, useState } from "react";
import { fmtNum } from "@/lib/format";
import type { Table } from "@/lib/types";

type Value = string | number | null;

/** One alignment and one precision per column, so figures line up. */
function columnFormat(rows: Value[][], col: number): { text: boolean; digits: number } {
  const numbers = rows.map((r) => r[col]).filter((v) => typeof v === "number");
  const digits = numbers.every(Number.isInteger) ? 0 : Math.max(...numbers.map(Math.abs)) < 10 ? 2 : 1;
  return { text: numbers.length === 0, digits };
}

/** Click a header to sort by that column; click again to flip; a third click restores the sheet's order. */
export default function SortableTable({ table }: { table: Table }) {
  const [sort, setSort] = useState<{ col: number; dir: 1 | -1 } | null>(null);
  const rows = useMemo(() => {
    if (!sort) return table.rows;
    const key = (v: Value) => (v === null ? Number.NEGATIVE_INFINITY : v);
    return [...table.rows].sort((a, b) => {
      const x = key(a[sort.col]), y = key(b[sort.col]);
      if (typeof x === "number" && typeof y === "number") return (x - y) * sort.dir;
      return String(x).localeCompare(String(y)) * sort.dir;
    });
  }, [table.rows, sort]);
  const format = useMemo(() => table.columns.map((_, i) => columnFormat(table.rows, i)), [table]);
  const click = (i: number) =>
    setSort((s) => (!s || s.col !== i ? { col: i, dir: -1 } : s.dir === -1 ? { col: i, dir: 1 } : null));

  return (
    <div className="tbl">
      <table>
        <thead>
          <tr>
            {table.columns.map((c, i) => (
              <th key={i} className={format[i].text ? "txt" : undefined}
                aria-sort={sort?.col === i ? (sort.dir === 1 ? "ascending" : "descending") : "none"}>
                <button type="button" onClick={() => click(i)} title="Sort">{c}{sort?.col === i && (sort.dir === 1 ? " ↑" : " ↓")}</button>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {r.map((v, j) => (
                <td key={j} className={format[j].text ? "txt" : undefined}>
                  {v === null || v === undefined ? "–" : typeof v === "number" ? fmtNum(v, format[j].digits) : v}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
