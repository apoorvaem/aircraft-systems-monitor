// The evidence table. It has one row for each sensor, and the sensors that moved first are at the top.
// This is the main tool of the game: it answers "what moved first?" and "what stayed normal?" in one look.
import { EvidenceRow, SENSORS, showValue } from "../api";
import { orderWord } from "../plain";
import { Sparkline } from "./Sparkline";
import { StatusBadge } from "./StatusBadge";

type EvidenceTableProps = {
  rows: EvidenceRow[];
  selected: string;
  onSelect: (sensor: string) => void;
};

// Writes a number with the unit of its sensor, like 80 PSI or 75%. Degrees and percent stay next to the number.
function withUnit(value: string | number, sensor: string) {
  const unit = SENSORS[sensor].unit;
  return unit === "%" || unit === "°C" ? value + unit : value + " " + unit;
}

// Writes how far a value is from normal, with a sign and its unit, like +5.2 PSI or -6.3 PSI.
function showChange(change: number, sensor: string) {
  if (change === 0) return withUnit(0, sensor);
  return withUnit((change > 0 ? "+" : "") + showValue(change), sensor);
}

export function EvidenceTable({ rows, selected, onSelect }: EvidenceTableProps) {
  return (
    <div className="table-wrapper">
      <table className="evidence">
        <thead>
          <tr>
            <th scope="col">Changed</th>
            <th scope="col">Sensor</th>
            <th scope="col">Now</th>
            <th scope="col">Change</th>
            <th scope="col">Trend</th>
            <th scope="col">Status</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={row.sensor} className={row.sensor === selected ? "row-selected" : ""}>
              <td className={row.order === null ? "moved steady" : "moved"}>{index > 0 && row.order !== null && rows[index - 1].order === row.order ? "Same Time" : orderWord(row.order)}</td>
              <th scope="row">
                <button className="sensor-button" onClick={() => onSelect(row.sensor)} aria-pressed={row.sensor === selected}>
                  {SENSORS[row.sensor].label}
                </button>
              </th>
              <td className="number">
                {withUnit(showValue(row.now), row.sensor)}
                <span className="normal-note">normal {withUnit(row.normal, row.sensor)}</span>
              </td>
              <td className="number">{showChange(row.change, row.sensor)}</td>
              <td>
                <Sparkline values={row.values} normal={row.normal} state={row.state} />
              </td>
              <td>
                <StatusBadge state={row.state} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
