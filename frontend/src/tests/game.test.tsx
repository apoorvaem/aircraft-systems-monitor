// Tests for the opening, the fleet, the case screen and the manual. The back end is replaced by a fake fetch, so no server is needed.
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import App from "../App";
import { CaseView, ClockView, EvidenceRow, ShiftView } from "../api";
import { EvidenceTable } from "../components/EvidenceTable";

// Makes one row of the evidence table.
function row(sensor: string, order: number | null, now: number, normal: number, state = "ok"): EvidenceRow {
  return { sensor, now, normal, change: Math.round((now - normal) * 10) / 10, moved_at: order, order, state, warn_limit: null, crit_limit: null, values: [normal, normal, now] };
}

// The night clock at the start of the night, not running.
const CLOCK: ClockView = { minutes: 120, text: "2:00 AM", running: false, minutes_per_second: 1 / 6, start: 120, dawn: 360 };

// A shift where nothing has been done yet.
function newShift(): ShiftView {
  return {
    shift_id: "s1",
    aircraft: [
      { number: 1, call_sign: "Heron 417", status: "open", finished_at: null, crew_report: "The cabin lights dimmed during the climb." },
      { number: 2, call_sign: "Merlin 238", status: "open", finished_at: null, crew_report: "The engine ran loud and hot." },
    ],
    cleared: 0,
    finished: false,
    rank: null,
    clock: CLOCK,
  };
}

// An aircraft with a power problem. The electrical power moved first and the fuel pump pressure moved after it.
function powerCase(): CaseView {
  return {
    call_sign: "Heron 417",
    crew_report: "The cabin lights dimmed during the climb.",
    attempts_left: 3,
    finished: false,
    outcome: null,
    finished_at: null,
    evidence: [row("bus_voltage_v", 1, 21.7, 28, "critical"), row("fuel_pressure_psi", 2, 0, 80, "critical"), row("engine_temp_c", null, 72, 72)],
    steps: 6,
    flight_steps: 3,
    causes: [
      { id: "power_unit", label: "The power unit is failing" },
      { id: "fuel_pump", label: "The fuel pump is worn out" },
    ],
    fixes: [
      { id: "reset_power", label: "Reset the power unit" },
      { id: "replace_pump", label: "Replace the fuel pump" },
    ],
    costs: { wait: 10, wrong_answer: 30, ground: 120 },
    time_log: [],
    clock: { ...CLOCK, running: true },
  };
}

const MANUAL = [
  { page: 1, title: "Engine Overheat", paragraphs: ["Reduce the engine workload first."] },
  { page: 2, title: "Clogged Fuel Filter", paragraphs: ["Replace the fuel filter."] },
];

// Makes a fake fetch that answers each address with the data given for it. Longer addresses are checked first.
function fakeBackend(answers: Record<string, unknown>) {
  const fake = vi.fn(async (url: string) => {
    const paths = Object.keys(answers).sort((a, b) => b.length - a.length);
    for (const path of paths) {
      if (String(url).endsWith(path)) {
        return { ok: true, status: 200, json: async () => answers[path] };
      }
    }
    return { ok: false, status: 404, json: async () => ({ detail: "not found" }) };
  });
  vi.stubGlobal("fetch", fake);
  return fake;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("EvidenceTable", () => {
  // The order in which the sensors moved should be written in words, and sensors that did not move are called steady.
  it("shows the order the sensors moved in", () => {
    render(
      <EvidenceTable
        rows={[row("bus_voltage_v", 1, 21.7, 28, "critical"), row("fuel_pressure_psi", 2, 0, 80, "critical"), row("engine_temp_c", null, 72, 72)]}
        selected="bus_voltage_v"
        onSelect={() => {}}
      />,
    );
    const rows = screen.getAllByRole("row");
    expect(within(rows[1]).getByText("1st")).toBeInTheDocument();
    expect(within(rows[2]).getByText("2nd")).toBeInTheDocument();
    expect(within(rows[3]).getByText("Steady")).toBeInTheDocument();
    expect(within(rows[1]).getByText("Act Now")).toHaveClass("badge-critical");
    expect(within(rows[1]).getByText("-6.3 V")).toBeInTheDocument();
    expect(within(rows[1]).getByText("normal 28 V")).toBeInTheDocument();
  });

  // Choosing a sensor tells the screen which chart to show.
  it("tells which sensor was chosen", async () => {
    const onSelect = vi.fn();
    render(<EvidenceTable rows={[row("bus_voltage_v", 1, 21.7, 28, "critical")]} selected="" onSelect={onSelect} />);
    await userEvent.click(screen.getByRole("button", { name: "Electrical power" }));
    expect(onSelect).toHaveBeenCalledWith("bus_voltage_v");
  });
});

describe("Opening and fleet", () => {
  // Before the night the radio message and the four callsigns are shown, and taking the shift shows the fleet.
  it("shows the radio message and then the aircraft", async () => {
    fakeBackend({ "/game/start": newShift() });
    render(<App />);
    expect(screen.getByText("Four flights and only one night.")).toBeInTheDocument();
    expect(screen.getByText("Can you find the faults before first light?")).toBeInTheDocument();
    expect(screen.getByText("Every aircraft has a fault. Fix it to clear the flight, or it does not fly.")).toBeInTheDocument();
    expect(screen.getByText("2:00 AM. Dispatch to night maintenance.")).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Flagged aircraft" })).toHaveTextContent("Osprey 351");

    await userEvent.click(screen.getByRole("button", { name: "Take Shift" }));
    expect(await screen.findByText("Heron 417")).toBeInTheDocument();
    expect(screen.getByText("The cabin lights dimmed during the climb.")).toBeInTheDocument();
    expect(screen.getByText("0 of 2 Cleared")).toBeInTheDocument();
    expect(screen.getByText("2:00 AM")).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Investigate" })).toHaveLength(2);
  });

  // A repaired aircraft gets a check mark and says when it was repaired.
  it("marks a repaired aircraft", async () => {
    const shift = newShift();
    shift.aircraft[0] = { ...shift.aircraft[0], status: "solved", finished_at: "3:10 AM" };
    shift.cleared = 1;
    fakeBackend({ "/game/start": shift, "/game/s1": shift });
    const { container } = render(<App />);
    await userEvent.click(screen.getByRole("button", { name: "Take Shift" }));
    expect(await screen.findByText("Cleared to Fly at 3:10 AM")).toBeInTheDocument();
    expect(screen.getByText("1 of 2 Cleared")).toBeInTheDocument();
    expect(container.querySelectorAll(".check")).toHaveLength(1);
    expect(container.querySelector(".strip-solved")).not.toBeNull();
  });

  // When every aircraft is done, the radio reads the morning report, then the ranks appear and the player's rank stays.
  it("shows the morning report when the night is over", async () => {
    const shift: ShiftView = {
      ...newShift(),
      aircraft: [
        { number: 1, call_sign: "Heron 417", status: "solved", finished_at: "3:10 AM", crew_report: "x" },
        { number: 2, call_sign: "Merlin 238", status: "out_of_time", finished_at: "6:00 AM", crew_report: "y" },
      ],
      cleared: 1,
      finished: true,
      rank: "Cadet",
      morning_report: { lines: ["Heron 417 is cleared to depart.", "Merlin 238 did not fly."], all_cleared: false },
    };
    fakeBackend({ "/game/start": shift, "/game/s1": shift });
    render(<App />);
    await userEvent.click(screen.getByRole("button", { name: "Take Shift" }));
    expect(await screen.findByRole("heading", { name: "Night Complete" })).toBeInTheDocument();
    expect(screen.getByText("Merlin 238 did not fly.")).toBeInTheDocument();
    expect(screen.getByText("Better luck next time...")).toBeInTheDocument();
    expect(await screen.findByText("Top Rank")).toBeInTheDocument();
    expect(screen.getByText("Starting Rank")).toBeInTheDocument();
    expect(await screen.findByText("Out of Time", {}, { timeout: 4000 })).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Review" })).toHaveLength(2);
    expect(screen.getByRole("button", { name: "Take Shift" })).toBeInTheDocument();
    expect(document.documentElement.getAttribute("data-dawn")).toBe("true");
  });
});

describe("Case screen", () => {
  // Opens the first aircraft of a new shift.
  async function openFirstCase(extra: Record<string, unknown> = {}) {
    const fake = fakeBackend({ "/game/start": newShift(), "/game/s1": newShift(), "/game/s1/1": powerCase(), "/game/manual": MANUAL, ...extra });
    render(<App />);
    await userEvent.click(screen.getByRole("button", { name: "Take Shift" }));
    await userEvent.click((await screen.findAllByRole("button", { name: "Investigate" }))[0]);
    await screen.findByRole("heading", { name: /Name the Cause/ });
    return fake;
  }

  // The case shows the evidence and the choices, and does not show the answer. The manual is on its own page.
  it("shows the evidence and the choices", async () => {
    await openFirstCase();
    expect(screen.getByRole("heading", { name: "Heron 417" })).toBeInTheDocument();
    expect(screen.getAllByText("Electrical power").length).toBeGreaterThan(0);
    expect(screen.queryByText("Page 2: Clogged Fuel Filter")).not.toBeInTheDocument();
    expect(screen.queryByText("Reading the Patterns")).not.toBeInTheDocument();
    expect(screen.getByLabelText("The power unit is failing")).toBeInTheDocument();
    expect(screen.getByLabelText("Reset the power unit")).toBeInTheDocument();
    expect(screen.queryByText("What Really Happened")).not.toBeInTheDocument();
  });

  // After a ground test the chart says which readings came from the last flight and which came from the tests.
  it("separates the last flight from the ground tests on the chart", async () => {
    const ran = { ...powerCase(), steps: 7, evidence: powerCase().evidence.map((row) => ({ ...row, values: [...row.values, row.values[row.values.length - 1]] })) };
    const fake = await openFirstCase({ "/game/s1/1/wait": { ...ran, penalty: { minutes: 10, reason: "You ran another test" } } });
    expect(screen.queryByText("Last Flight")).not.toBeInTheDocument();
    expect(screen.queryByText("Ground Tests")).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Run Another Test" }));
    expect(await screen.findByText("Ground Tests")).toBeInTheDocument();
    expect(fake).toBeDefined();
  });

  // Two sensors that change at the same moment do not both say 1st. The second one says Same Time.
  it("shows Same Time for a sensor that changed together with the one above it", async () => {
    const base = powerCase();
    const rows = base.evidence.map((row, index) => ({ ...row, order: index < 2 ? 1 : null }));
    await openFirstCase({ "/game/s1/1": { ...base, evidence: rows } });
    expect(screen.getAllByText("1st")).toHaveLength(1);
    expect(screen.getByText("Same Time")).toBeInTheDocument();
  });

  // The answer cannot be sent before both a cause and a fix are chosen, but grounding needs neither.
  it("needs a cause and a fix before the answer can be sent", async () => {
    await openFirstCase();
    const submit = screen.getByRole("button", { name: "Confirm Repair" });
    expect(submit).toBeDisabled();
    expect(screen.getByText("Pick a cause and a repair to confirm.")).toBeInTheDocument();
    await userEvent.click(screen.getByLabelText("Reset the power unit"));
    expect(submit).toBeDisabled();
    await userEvent.click(screen.getByLabelText("The power unit is failing"));
    expect(submit).toBeEnabled();
    expect(screen.getByRole("button", { name: /Hand Off to Heavy Maintenance/ })).toBeEnabled();
  });

  // Opening the manual from an aircraft keeps that aircraft: the player can go back to it and their choices are still there.
  it("goes back to the same aircraft after visiting the manual", async () => {
    await openFirstCase();
    await userEvent.click(screen.getByLabelText("The power unit is failing"));
    await userEvent.click(screen.getByRole("button", { name: "Manual" }));
    expect(await screen.findByRole("heading", { name: "Manual" })).toBeInTheDocument();
    expect(screen.getByText("The night clock keeps running while you read.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Back to Heron 417" }));
    expect(screen.getByRole("heading", { name: "Heron 417" })).toBeVisible();
    expect(screen.getByLabelText("The power unit is failing")).toBeChecked();
  });

  // The Fleet tab in the top bar goes back to the same aircraft when the player is in the manual.
  it("goes back to the aircraft from the Fleet tab in the manual", async () => {
    await openFirstCase();
    await userEvent.click(screen.getByRole("button", { name: "Manual" }));
    const nav = screen.getByRole("navigation", { name: "Main" });
    await userEvent.click(within(nav).getByRole("button", { name: "Fleet" }));
    expect(screen.getByRole("heading", { name: "Heron 417" })).toBeVisible();
  });

  // The aircraft page has no manual panel, so the manual lives only on its own page.
  it("has no manual panel on the aircraft page", async () => {
    await openFirstCase();
    expect(screen.queryByText("Search the Manual")).not.toBeInTheDocument();
  });

  // Grounding asks for a confirmation first, because it costs two hours and cannot be undone.
  it("asks before grounding an aircraft", async () => {
    const grounded = {
      ...powerCase(),
      finished: true,
      outcome: "grounded",
      result: { cause_right: false, fix_right: false, grounded: true },
      debrief: { right_cause: "The power unit is failing", right_repair: "Reset the power unit", story: "story", three_questions: [], total_minutes: 120 },
    };
    const fake = await openFirstCase({ "/game/s1/1/answer": grounded });
    await userEvent.click(screen.getByRole("button", { name: /Hand Off to Heavy Maintenance/ }));
    expect(screen.getByText(/Hand off Heron 417 to heavy maintenance\? This adds 2 hours/)).toBeInTheDocument();
    expect(fake.mock.calls.some((call) => String(call[0]).endsWith("/answer"))).toBe(false);
    await userEvent.click(screen.getByRole("button", { name: "Keep Working" }));
    expect(screen.queryByText(/This adds 2 hours/)).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /Hand Off to Heavy Maintenance/ }));
    await userEvent.click(screen.getByRole("button", { name: "Yes, Hand It Off" }));
    expect(await screen.findByText("Sent to Heavy Maintenance")).toBeInTheDocument();
  });

  // A wrong answer says which part was wrong and what it cost, but not the right answer.
  it("says which part of a wrong answer was wrong", async () => {
    const wrong = { ...powerCase(), attempts_left: 2, result: { cause_right: false, fix_right: true }, penalty: { minutes: 30, reason: "Wrong answer, the fault got worse" } };
    await openFirstCase({ "/game/s1/1/answer": wrong });
    await userEvent.click(screen.getByLabelText("The fuel pump is worn out"));
    await userEvent.click(screen.getByLabelText("Reset the power unit"));
    await userEvent.click(screen.getByRole("button", { name: "Confirm Repair" }));

    expect(await screen.findByText(/The repair would work, but the cause was not right\. The clock moved on 30 minutes/)).toBeInTheDocument();
    expect(screen.getByText("+30 min. Wrong answer, the fault got worse.")).toBeInTheDocument();
  });

  // After the right answer the debrief explains what really happened, and the choices are gone.
  it("shows the debrief when the case is solved", async () => {
    const solved: CaseView = {
      ...powerCase(),
      finished: true,
      outcome: "solved",
      finished_at: "3:02 AM",
      time_log: [{ minutes: 10, reason: "You ran another test" }],
      result: { cause_right: true, fix_right: true },
      debrief: {
        right_cause: "The power unit is failing",
        right_repair: "Reset the power unit",
        story: "The power unit started to fail.",
        three_questions: [{ question: "What Moved First?", answer: "Electrical power moved first." }],
        total_minutes: 12,
      },
    };
    await openFirstCase({ "/game/s1/1/answer": solved });
    await userEvent.click(screen.getByLabelText("The power unit is failing"));
    await userEvent.click(screen.getByLabelText("Reset the power unit"));
    await userEvent.click(screen.getByRole("button", { name: "Confirm Repair" }));

    expect(await screen.findByText("Cleared to Fly")).toBeInTheDocument();
    expect(screen.getByText("The power unit started to fail.")).toBeInTheDocument();
    expect(screen.getByText("The cause")).toBeInTheDocument();
    expect(screen.getByText("The repair")).toBeInTheDocument();
    expect(screen.getByText("You ran another test")).toBeInTheDocument();
    expect(screen.getByText("Total on This Aircraft")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Confirm Repair" })).not.toBeInTheDocument();
  });

  // Waiting sends the request and tells the player that ten minutes were added.
  it("tells the player when time is added by waiting", async () => {
    const waited = { ...powerCase(), time_log: [{ minutes: 10, reason: "You ran another test" }], penalty: { minutes: 10, reason: "You ran another test" } };
    await openFirstCase({ "/game/s1/1/wait": waited });
    await userEvent.click(screen.getByRole("button", { name: "Run Another Test" }));
    expect(await screen.findByText("+10 min. You ran another test.")).toBeInTheDocument();
  });

  // The crew report and the instruction lines explain each step.
  it("explains each step", async () => {
    await openFirstCase();
    expect(screen.getByText(/The cabin lights dimmed during the climb/)).toBeInTheDocument();
    expect(screen.getByText("The flight data and your ground tests are below.")).toBeInTheDocument();
    expect(screen.getByText("Pick what is really causing the problem.")).toBeInTheDocument();
    expect(screen.getByText("Pick the repair that fixes that cause.")).toBeInTheDocument();
  });
});

describe("Manual screen", () => {
  // The manual page lists every page of the manual.
  it("lists the manual pages", async () => {
    fakeBackend({ "/game/manual": MANUAL });
    render(<App />);
    await userEvent.click(screen.getByRole("button", { name: "Manual" }));
    expect(await screen.findByText("Page 1: Engine Overheat")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Ask" })).toBeInTheDocument();
  });
});
