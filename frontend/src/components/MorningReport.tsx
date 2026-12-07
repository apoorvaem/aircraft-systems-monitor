// The morning report. It is the last screen of the night. The radio reads out which flights could depart,
// then the three ranks appear and all but the player's rank fade away. At the end the player can review every aircraft.
import { useEffect, useMemo, useState } from "react";

import { AircraftLine, ShiftView } from "../api";
import { Radio } from "./Radio";

type MorningReportProps = {
  shift: ShiftView;
  starting: boolean;
  onReview: (number: number) => void;
  onNewNight: () => void;
};

// The three ranks from best to first, each with a label so the player can see which one is the best.
const RANKS = [
  { name: "Chief", label: "Top Rank" },
  { name: "Technician", label: "Middle Rank" },
  { name: "Cadet", label: "Starting Rank" },
];

// What happened to one aircraft, in a few words.
function outcomeText(line: AircraftLine): string {
  if (line.status === "solved") return "Cleared to Depart";
  if (line.status === "grounded") return "Sent to Heavy Maintenance";
  if (line.status === "out_of_time") return "Out of Time";
  return "Could Not Be Cleared";
}

export function MorningReport({ shift, starting, onReview, onNewNight }: MorningReportProps) {
  const report = shift.morning_report!;

  // The radio has finished its message, and then the other ranks have faded away.
  const [heard, setHeard] = useState(false);
  const [picked, setPicked] = useState(false);

  // The message the radio types: first light, then one line for each aircraft.
  // It is made only once, because the radio starts typing again whenever it gets a new message.
  const message = useMemo(() => {
    const lines = ["6:00 AM. First light.", "Dispatch to night maintenance. Morning report.", ...report.lines];
    lines.push(report.all_cleared ? "All four flights have been cleared. Well done." : "Better luck next time...");
    return lines;
  }, [report]);

  // A moment after the message ends, the ranks that were not earned fade away.
  useEffect(() => {
    if (!heard) return;
    const timer = setTimeout(() => setPicked(true), 1500);
    return () => clearTimeout(timer);
  }, [heard]);

  return (
    <section className="morning" aria-live="polite">
      <h1>Night Complete</h1>
      <Radio lines={message} onDone={() => setHeard(true)} />

      {heard && (
        <div className={picked ? "rank-ladder rank-picked" : "rank-ladder"} aria-label={"Your rank is " + shift.rank}>
          {RANKS.map((rank) => (
            <div key={rank.name} className={rank.name === shift.rank ? "rank-step rank-earned" : "rank-step"}>
              <span className="rank-label">{rank.label}</span>
              <span className="rank-name">{rank.name}</span>
            </div>
          ))}
        </div>
      )}

      {picked && (
        <div className="morning-end">
          <ul className="morning-list">
            {shift.aircraft.map((line) => (
              <li key={line.number} className={"morning-row morning-" + line.status}>
                <span>
                  <strong>{line.call_sign}</strong> {outcomeText(line)}
                </span>
                <button className="quiet-button" onClick={() => onReview(line.number)}>
                  Review
                </button>
              </li>
            ))}
          </ul>
          <button className="big-button" onClick={onNewNight} disabled={starting}>
            {starting ? "Starting..." : "Take Shift"}
          </button>
        </div>
      )}
    </section>
  );
}
