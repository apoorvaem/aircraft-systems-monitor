// The fleet screen. Before the night starts it shows the radio message from dispatch.
// During the night it shows the four aircraft like strips on an operations desk.
import { useEffect, useState } from "react";

import { ShiftView, request } from "../api";
import { ErrorMessage } from "../components/ErrorMessage";
import { Radio } from "../components/Radio";
import { MorningReport } from "../components/MorningReport";

type FleetProps = {
  apiKey: string;
  shift: ShiftView | null;
  onShift: (shift: ShiftView) => void;
  onOpenCase: (number: number) => void;
};

// The message that dispatch sends over the radio.
const MESSAGE = ["2:00 AM. Dispatch to night maintenance.", "Four aircraft landed with faults flagged.", "First flights leave at 6:00 AM.", "Nobody departs until you say so."];

// The four aircraft are always the same. Only their problems change from night to night.
const FLEET = ["Heron 417", "Merlin 238", "Raven 906", "Osprey 351"];

// A small four-point star, like a glint of light on polished metal.
function Sparkle({ className }: { className: string }) {
  return (
    <svg viewBox="0 0 40 40" className={"sparkle " + className} aria-hidden="true">
      <path d="M20 0 C21.5 13 27 18.5 40 20 C27 21.5 21.5 27 20 40 C18.5 27 13 21.5 0 20 C13 18.5 18.5 13 20 0 Z" />
    </svg>
  );
}

// A small check mark that shows an aircraft is cleared.
function Check() {
  return (
    <svg viewBox="0 0 24 24" className="check" aria-hidden="true">
      <circle cx="12" cy="12" r="10" fill="none" />
      <polyline points="7,12.5 10.5,16 17,8.5" fill="none" />
    </svg>
  );
}

export function Fleet({ apiKey, shift, onShift, onOpenCase }: FleetProps) {
  const [error, setError] = useState("");
  const [starting, setStarting] = useState(false);
  const shiftId = shift?.shift_id;

  // When the fleet is shown again after a case, it is loaded again so the finished aircraft are up to date.
  useEffect(() => {
    if (shiftId) {
      request<ShiftView>("/game/" + shiftId, apiKey)
        .then(onShift)
        .catch((problem) => setError((problem as Error).message));
    }
    // The fleet only needs to load when it is shown, so onShift is left out on purpose.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [shiftId, apiKey]);

  // Starts a new night with the same four aircraft and new problems.
  async function startShift() {
    setStarting(true);
    try {
      onShift(await request<ShiftView>("/game/start", apiKey, "POST"));
      setError("");
      window.scrollTo(0, 0);
    } catch (problem) {
      setError((problem as Error).message);
    }
    setStarting(false);
  }

  if (shift === null) {
    return (
      <section className="briefing">
        <div className="title-wrap">
          <h1 className="title-chrome">Nighthawk</h1>
          <Sparkle className="sparkle-a" />
          <Sparkle className="sparkle-b" />
        </div>
        <p className="tagline">
          <span>Four flights and only one night.</span>
          <span>Can you find the faults before first light?</span>
        </p>

        <Radio lines={MESSAGE} />

        <ul className="tags" aria-label="Flagged aircraft">
          {FLEET.map((name) => (
            <li key={name} className="tag">
              {name}
            </li>
          ))}
        </ul>

        <ol className="rules">
          <li>Every aircraft has a fault. Fix it to clear the flight, or it does not fly.</li>
          <li>Read the evidence and the manual, then pick the cause and the repair.</li>
          <li>Wrong answers and extra tests add time to the clock. At 6:00 AM the night is over.</li>
        </ol>

        <ErrorMessage message={error} />
        <button className="big-button" onClick={startShift} disabled={starting}>
          {starting ? "Starting..." : "Take Shift"}
        </button>
      </section>
    );
  }

  // Once all four aircraft are done, the night is over and the morning report is shown.
  if (shift.finished && shift.morning_report) {
    return <MorningReport shift={shift} starting={starting} onReview={onOpenCase} onNewNight={startShift} />;
  }

  return (
    <section>
      <div className="board-header">
        <h1>Fleet</h1>
        <p className="muted">
          {shift.cleared} of {shift.aircraft.length} Cleared
        </p>
      </div>

      <ErrorMessage message={error} />

      <details className="how-to">
        <summary>How to Play</summary>
        <ul>
          <li>Every aircraft has a fault. Fix it to clear the flight, or it does not fly.</li>
          <li>The aircraft are in the hangar. Open one, read the flight data and run ground tests. The crew report says what they noticed.</li>
          <li>Use the manual to check what you think. Pick the cause and the repair.</li>
          <li>The clock runs while an aircraft or the manual is open and pauses when you come back here.</li>
          <li>Wrong answers and extra tests add time. At 6:00 AM the night is over.</li>
        </ul>
      </details>

      <ul className="strips">
        {shift.aircraft.map((line) => {
          const open = line.status === "open";
          return (
            <li key={line.number} className={"strip strip-" + line.status}>
              <div className="strip-name">
                {line.status === "solved" && <Check />}
                {line.call_sign}
              </div>
              <div className="strip-text">
                {open && <span className="crew-line">{line.crew_report}</span>}
                {line.status === "solved" && <span className="done">Cleared to Fly at {line.finished_at}</span>}
                {line.status === "grounded" && <span className="done">Sent to Heavy Maintenance at {line.finished_at}</span>}
                {line.status === "failed" && <span className="done">Could Not Be Cleared</span>}
                {line.status === "out_of_time" && <span className="done">Out of Time</span>}
              </div>
              <button className={open ? "" : "quiet-button"} onClick={() => onOpenCase(line.number)}>
                {open ? "Investigate" : "Review"}
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
