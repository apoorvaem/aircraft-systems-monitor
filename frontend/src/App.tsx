// The main part of the application. It shows the top bar with the night clock and the screen that is open: the fleet, one case, or the manual.
import { useEffect, useState } from "react";

import { ClockView, Penalty, ShiftView, request } from "./api";
import { Clock } from "./components/Clock";
import { FirstLight } from "./components/FirstLight";
import { Case } from "./pages/Case";
import { Fleet } from "./pages/Fleet";
import { Manual } from "./pages/Manual";

export default function App() {
  const [screen, setScreen] = useState<"board" | "case" | "manual" | "dawn">("board");
  const [shift, setShift] = useState<ShiftView | null>(null);
  const [caseNumber, setCaseNumber] = useState(1);

  // True while an aircraft is open. It stays true when the player visits the manual, so they can come back to the same aircraft.
  const [caseOpen, setCaseOpen] = useState(false);
  const [clock, setClock] = useState<ClockView | null>(null);

  // The text that tells the player that time was added. It disappears after a few seconds.
  const [notice, setNotice] = useState("");

  useEffect(() => {
    if (notice === "") return;
    const timer = setTimeout(() => setNotice(""), 4000);
    return () => clearTimeout(timer);
  }, [notice]);

  // The morning colours are used once the night is over, so the player can see that first light has come.
  useEffect(() => {
    if (shift !== null && shift.finished && screen !== "dawn") {
      document.documentElement.setAttribute("data-dawn", "true");
    } else {
      document.documentElement.removeAttribute("data-dawn");
    }
  }, [shift, screen]);

  // Every request uses the demo key. Roles exist in the back end, but nobody who plays has to deal with keys.
  const apiKey = "admin-demo-key";

  // Keeps the shift and its clock together whenever the fleet is loaded.
  function updateShift(view: ShiftView) {
    setShift(view);
    setClock(view.clock);
    if (view.finished) setNotice("");
  }

  // Tells the player how many minutes were added and why.
  function showPenalty(penalty: Penalty) {
    setNotice("+" + penalty.minutes + " min. " + penalty.reason + ".");
  }

  // Called when the clock reaches first light. The back end ends the night, and the player sees that it is over.
  async function endNight() {
    if (shift === null || shift.finished) return;
    try {
      const view = await request<ShiftView>("/game/" + shift.shift_id, apiKey);
      updateShift(view);
      if (view.finished) {
        setCaseOpen(false);
        setScreen("dawn");
        window.scrollTo(0, 0);
      }
    } catch {
      // If the night cannot be ended now, it is ended the next time the game server is asked.
    }
  }

  // Stops the clock for the open aircraft, so time does not pass while the player is on the fleet screen.
  async function closeCase() {
    if (caseOpen && shift !== null) {
      try {
        setClock(await request<ClockView>("/game/" + shift.shift_id + "/" + caseNumber + "/leave", apiKey, "POST"));
      } catch {
        // If the clock cannot be stopped now, the back end stops counting after two minutes anyway.
      }
    }
    setCaseOpen(false);
  }

  // Opens the case of one aircraft and starts at the top of the screen.
  function openCase(number: number) {
    setCaseNumber(number);
    setCaseOpen(true);
    setScreen("case");
    window.scrollTo(0, 0);
  }

  // Opens the manual. If an aircraft is open it stays open, so the clock keeps running while the player reads.
  function openManual() {
    setScreen("manual");
    window.scrollTo(0, 0);
  }

  // Goes back to the fleet. The fleet is loaded first, so it never shows an aircraft as open after its case is over.
  async function backToBoard() {
    await closeCase();
    if (shift !== null) {
      try {
        updateShift(await request<ShiftView>("/game/" + shift.shift_id, apiKey));
      } catch {
        // If the fleet cannot be loaded now, it tries again when it is shown.
      }
    }
    setScreen("board");
    window.scrollTo(0, 0);
  }

  const openName = shift !== null && caseOpen ? shift.aircraft[caseNumber - 1].call_sign : "";

  return (
    <div className="shell">
      <div className="backdrop" aria-hidden="true">
        <div className="horizon-glow" />
        <div className="grid-floor" />
      </div>
      <header className="topbar">
        <div className="brand">Nighthawk</div>
        {clock !== null && <Clock clock={clock} notice={notice} onDawn={endNight} />}
        <nav aria-label="Main">
          {/* From the manual with an aircraft open, Fleet goes back to that aircraft. Anywhere else it goes to the fleet. */}
          <button className={screen === "board" || screen === "case" ? "nav-button active" : "nav-button"} onClick={screen === "manual" && caseOpen ? () => setScreen("case") : backToBoard}>
            Fleet
          </button>
          <button className={screen === "manual" ? "nav-button active" : "nav-button"} onClick={openManual}>
            Manual
          </button>
        </nav>
      </header>

      <main className="content">
        {screen === "board" && <Fleet apiKey={apiKey} shift={shift} onShift={updateShift} onOpenCase={openCase} />}
        {caseOpen && shift !== null && (
          <div hidden={screen !== "case"}>
            <Case key={caseNumber} apiKey={apiKey} shiftId={shift.shift_id} number={caseNumber} onBack={backToBoard} onClock={setClock} onPenalty={showPenalty} />
          </div>
        )}
        {screen === "dawn" && <FirstLight onContinue={() => setScreen("board")} />}
        {screen === "manual" && <Manual apiKey={apiKey} backName={openName} onBack={() => setScreen("case")} clockRunning={caseOpen} />}
      </main>
    </div>
  );
}
