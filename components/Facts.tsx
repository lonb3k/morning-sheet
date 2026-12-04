export interface Fact {
  label: string;
  value: string;
  note?: React.ReactNode;
}

/** The one way this site shows numbers outside data tables: what it is, how much, and a word of context. */
export default function Facts({ rows }: { rows: Fact[] }) {
  return (
    <table className="facts">
      <tbody>
        {rows.map((r, i) => (
          <tr key={i}>
            <th scope="row">{r.label}</th>
            <td className="value">{r.value}</td>
            <td className="note">{r.note}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
