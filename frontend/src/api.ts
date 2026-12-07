// The address of the back end. It can be changed with the VITE_API_URL setting.
export const BASE_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

// The sensors that an aircraft has, with a readable name and the unit.
export const SENSORS: Record<string, { label: string; unit: string }> = {
  engine_temp_c: { label: "Engine temperature", unit: "°C" },
  engine_rpm: { label: "Engine speed", unit: "RPM" },
  fuel_level_pct: { label: "Fuel level", unit: "%" },
  fuel_pressure_psi: { label: "Fuel pump pressure", unit: "PSI" },
  bus_voltage_v: { label: "Electrical power", unit: "V" },
};

// The night clock. The back end says what time it is, and the screen keeps it ticking while a case is open.
export type ClockView = {
  minutes: number;
  text: string;
  running: boolean;
  minutes_per_second: number;
  start: number;
  dawn: number;
};

// Minutes that were added to the clock, and why. The player is told about every one of them.
export type Penalty = { minutes: number; reason: string };

// One line of the fleet. Before the case is over it shows what the crew reported.
export type AircraftLine = {
  number: number;
  call_sign: string;
  status: string;
  finished_at: string | null;
  crew_report: string;
};

// The dispatcher's report at the end of the night.
export type MorningReport = { lines: string[]; all_cleared: boolean };

export type ShiftView = {
  shift_id: string;
  aircraft: AircraftLine[];
  cleared: number;
  finished: boolean;
  rank: string | null;
  clock: ClockView;
  morning_report?: MorningReport;
};

// One row of the evidence table.
export type EvidenceRow = {
  sensor: string;
  now: number;
  normal: number;
  change: number;
  moved_at: number | null;
  order: number | null;
  state: string;
  warn_limit: number | null;
  crit_limit: number | null;
  values: number[];
};

export type Debrief = {
  right_cause: string;
  right_repair: string;
  story: string;
  three_questions: { question: string; answer: string; page?: string }[];
  total_minutes: number;
};

// Everything the player can see about one aircraft. The cause is only inside the debrief, once the case is over.
export type CaseView = {
  call_sign: string;
  crew_report: string;
  attempts_left: number;
  finished: boolean;
  outcome: string | null;
  finished_at: string | null;
  evidence: EvidenceRow[];
  steps: number;
  flight_steps: number;
  causes: { id: string; label: string }[];
  fixes: { id: string; label: string }[];
  costs: { wait: number; wrong_answer: number; ground: number };
  time_log: Penalty[];
  clock: ClockView;
  penalty?: Penalty | null;
  debrief?: Debrief;
  result?: { cause_right: boolean; fix_right: boolean; grounded?: boolean };
};

export type ManualPage = { page: number; title: string; paragraphs: string[] };

export type Source = { page: number; title: string; score: number };

export type AskResult = { answer: string; sources: Source[]; used_language_model: boolean };

// Sends a request to the back end with the API key and returns the data.
// If the back end answers with an error, an Error is thrown with the message the back end gave.
export async function request<T>(path: string, apiKey: string, method = "GET", body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(BASE_URL + path, {
      method,
      headers: { "X-API-Key": apiKey, "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    // The request never reached the back end, so the player is told what to check.
    throw new Error("Cannot reach the game server. Check that the back end is running, then try again.");
  }

  if (!response.ok) {
    let message = "Request failed (" + response.status + ")";
    try {
      const data = await response.json();
      if (data.detail) {
        message = String(data.detail);
      }
    } catch {
      // The error did not have a message, so the status is used.
    }
    throw new Error(message);
  }

  return (await response.json()) as T;
}

// Rounds a sensor value to one decimal for display, so 3011.671 is shown as 3011.7.
export function showValue(value: number) {
  return Math.round(value * 10) / 10;
}
