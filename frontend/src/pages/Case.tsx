// The case screen for one aircraft. The player reads the evidence, picks the cause and a repair,
// and reads what really happened.
import { useEffect, useState } from "react";

import { CaseView, ClockView, Penalty, SENSORS, request } from "../api";
import { ErrorMessage } from "../components/ErrorMessage";
import { EvidenceTable } from "../components/EvidenceTable";
import { LineChart } from "../components/LineChart";
import { showMinutes } from "../plain";

type CaseProps = {
  apiKey: string;
  shiftId: string;
  number: number;
  onBack: () => void;
  onClock: (clock: ClockView) => void;
  onPenalty: (penalty: Penalty) => void;
};

export function Case({ apiKey, shiftId, number, onBack, onClock, onPenalty }: CaseProps) {
  const [game, setGame] = useState<CaseView | null>(null);
  const [selected, setSelected] = useState("");
  const [cause, setCause] = useState("");
  const [fix, setFix] = useState("");
  const [feedback, setFeedback] = useState("");
  const [error, setError] = useState("");

  // True while a request is on its way, so buttons cannot be pressed twice.
  const [busy, setBusy] = useState(false);

  // True after "Ground the aircraft" is pressed, until the player confirms or changes their mind.
  const [askGround, setAskGround] = useState(false);

  const path = "/game/" + shiftId + "/" + number;

  // Loads the aircraft when the screen is opened. The first row of the evidence table is shown in the chart.
  useEffect(() => {
    request<CaseView>(path, apiKey)
      .then((view) => {
        setGame(view);
        onClock(view.clock);
        setSelected(view.evidence[0].sensor);
      })
      .catch((problem) => setError((problem as Error).message));
    // The clock is only passed on once when the case opens, so onClock is left out on purpose.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, apiKey]);

  // Takes an answer from the back end: shows it, updates the clock and tells the player about any added time.
  function take(view: CaseView) {
    setGame(view);
    onClock(view.clock);
    if (view.penalty) {
      onPenalty(view.penalty);
    }
  }

  // Lets ten minutes pass, which adds time to the clock and shows how the problem develops.
  async function wait() {
    setBusy(true);
    try {
      take(await request<CaseView>(path + "/wait", apiKey, "POST"));
      setFeedback("");
      setError("");
    } catch (problem) {
      setError((problem as Error).message);
    }
    setBusy(false);
  }

  // Sends the chosen cause and repair. The answer says which part was wrong, but never what the right one is.
  async function submit(chosenCause: string, chosenFix: string) {
    setBusy(true);
    setAskGround(false);
    try {
      const answer = await request<CaseView>(path + "/answer", apiKey, "POST", { cause: chosenCause, fix: chosenFix });
      take(answer);
      setError("");
      setFeedback(describeResult(answer));
    } catch (problem) {
      setError((problem as Error).message);
    }
    setBusy(false);
  }

  // Writes one or two sentences about the answer that was just given.
  function describeResult(answer: CaseView) {
    const result = answer.result;
    if (!result || result.grounded || (result.cause_right && result.fix_right)) {
      return "";
    }
    let text = "Neither the cause nor the repair was right.";
    if (result.cause_right) {
      text = "The cause was right, but the repair was not.";
    } else if (result.fix_right) {
      text = "The repair would work, but the cause was not right.";
    }
    return text + " The clock moved on " + showMinutes(answer.costs.wrong_answer) + " and the fault got worse. Look at the evidence again.";
  }

  if (game === null) {
    return (
      <section>
        <button className="link-button" onClick={onBack}>
          Back to the Fleet
        </button>
        {error === "" && <p className="loading">Loading the aircraft...</p>}
        <ErrorMessage message={error} />
      </section>
    );
  }

  const chosen = game.evidence.find((row) => row.sensor === selected) ?? game.evidence[0];

  return (
    <section>
      <button className="link-button" onClick={onBack}>
        Back to the Fleet
      </button>

      <div className="case-header">
        <h1>{game.call_sign}</h1>
        <dl className="stats">
          <div>
            <dt>Wrong Answers Left</dt>
            <dd>{game.attempts_left}</dd>
          </div>
        </dl>
      </div>

      <p className="crew-report">
        <strong>Crew report.</strong> {game.crew_report}
      </p>

      <ErrorMessage message={error} />

      {game.time_log.length > 0 && !game.finished && (
        <details className="time-log">
          <summary>Time Added on This Aircraft</summary>
          <ul className="plain-list">
            {game.time_log.map((entry, index) => (
              <li key={index}>
                {entry.minutes} min. {entry.reason}.
              </li>
            ))}
          </ul>
        </details>
      )}

      <h2 className="step-title">
        <span className="step-number">1</span> Read the Evidence
      </h2>
      <p className="instruction">The flight data and your ground tests are below.</p>
      <div className="case-grid">
        <div className="panel">
          <EvidenceTable rows={game.evidence} selected={chosen.sensor} onSelect={setSelected} />
          <h3>{SENSORS[chosen.sensor].label}</h3>
          <LineChart values={chosen.values} flightSteps={game.flight_steps} label={SENSORS[chosen.sensor].label + " over time"} warnLimit={chosen.warn_limit} critLimit={chosen.crit_limit} />
          {!game.finished && (
            <div className="wait">
              <button className="quiet-button" onClick={wait} disabled={busy}>
                Run Another Test
              </button>
              <span className="muted">Adds {game.costs.wait} minutes. A new test reveals updated fault data as the aircraft runs.</span>
            </div>
          )}
        </div>
      </div>

      {game.finished && game.debrief ? (
        <Debrief game={game} onBack={onBack} />
      ) : (
        <>
          <h2 className="step-title">
            <span className="step-number">2</span> Name the Cause
          </h2>
          <p className="instruction">Pick what is really causing the problem.</p>
          <fieldset className="choices choices-two">
            <legend className="visually-hidden">What is the real cause?</legend>
            {game.causes.map((item) => (
              <label key={item.id} className={cause === item.id ? "choice choice-picked" : "choice"}>
                <input type="radio" name="cause" value={item.id} checked={cause === item.id} onChange={() => setCause(item.id)} />
                {item.label}
              </label>
            ))}
          </fieldset>

          <h2 className="step-title">
            <span className="step-number">3</span> Choose the Repair
          </h2>
          <p className="instruction">Pick the repair that fixes that cause.</p>
          <fieldset className="choices">
            <legend className="visually-hidden">What will you do about it?</legend>
            {game.fixes.map((item) => (
              <label key={item.id} className={fix === item.id ? "choice choice-picked" : "choice"}>
                <input type="radio" name="fix" value={item.id} checked={fix === item.id} onChange={() => setFix(item.id)} />
                {item.label}
              </label>
            ))}
          </fieldset>

          {feedback !== "" && (
            <p className="alert" role="status">
              {feedback}
            </p>
          )}

          <div className="row">
            <button className="confirm-button" disabled={cause === "" || fix === "" || busy} onClick={() => submit(cause, fix)}>
              Confirm Repair
            </button>
            {!askGround && (
              <button className="quiet-button" onClick={() => setAskGround(true)} disabled={busy}>
                Hand Off to Heavy Maintenance (+{showMinutes(game.costs.ground)})
              </button>
            )}
          </div>
          {(cause === "" || fix === "") && <p className="disabled-reason">Pick a cause and a repair to confirm.</p>}

          {askGround && (
            <div className="confirm" role="alertdialog" aria-label="Confirm hand-off">
              <p>
                Hand off {game.call_sign} to heavy maintenance? This adds {showMinutes(game.costs.ground)} to the clock and ends the case. You will not fix the problem tonight, and the aircraft will
                not fly.
              </p>
              <div className="row">
                <button onClick={() => submit("", "ground")} disabled={busy}>
                  Yes, Hand It Off
                </button>
                <button className="quiet-button" onClick={() => setAskGround(false)}>
                  Keep Working
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </section>
  );
}

// Shows what really happened once the case is over. It is split into blocks so it is easy to scan:
// the result, the story, the right answers, three questions to check the reasoning, and where the time went.
function Debrief({ game, onBack }: { game: CaseView; onBack: () => void }) {
  const debrief = game.debrief!;
  let headline = "Could Not Be Cleared";
  if (game.outcome === "solved") {
    headline = "Cleared to Fly";
  } else if (game.outcome === "grounded") {
    headline = "Sent to Heavy Maintenance";
  } else if (game.outcome === "out_of_time") {
    headline = "Out of Time";
  }

  return (
    <div className="panel debrief" aria-live="polite">
      <h2 className={"debrief-title debrief-" + game.outcome}>{headline}</h2>

      <div className="story-box">
        <h3>What Really Happened</h3>
        <p>{debrief.story}</p>
      </div>

      <div className="answer-cards">
        <div className="answer-card">
          <span className="answer-label">The cause</span>
          <strong>{debrief.right_cause}</strong>
        </div>
        <div className="answer-card">
          <span className="answer-label">The repair</span>
          <strong>{debrief.right_repair}</strong>
        </div>
      </div>

      <h3>Three Questions to Check Your Reasoning</h3>
      <ol className="questions">
        {debrief.three_questions.map((item) => (
          <li key={item.question}>
            <h4>{item.question}</h4>
            {item.page ? (
              <blockquote className="manual-quote">
                {item.answer.split("\n\n").map((paragraph, index) => (
                  <p key={index}>{paragraph}</p>
                ))}
                <cite>Manual page: {item.page}</cite>
              </blockquote>
            ) : (
              <p>{item.answer}</p>
            )}
          </li>
        ))}
      </ol>

      <h3>Where the Time Went</h3>
      <table className="time-table">
        <tbody>
          {game.time_log.length === 0 && (
            <tr>
              <td colSpan={2}>Nothing was added.</td>
            </tr>
          )}
          {game.time_log.map((entry, index) => (
            <tr key={index}>
              <td className="number">{entry.minutes} min</td>
              <td>{entry.reason}</td>
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr>
            <td className="number">{showMinutes(debrief.total_minutes) || "0 minutes"}</td>
            <td>Total on This Aircraft</td>
          </tr>
        </tfoot>
      </table>

      <button onClick={onBack}>Back to the Fleet</button>
    </div>
  );
}
