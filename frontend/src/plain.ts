// Turns the technical words of the back end into plain words that anyone can understand.

// The words shown for each state.
const STATE_WORDS: Record<string, string> = {
  ok: "Normal",
  warning: "Check Soon",
  critical: "Act Now",
};

// Returns the plain word for a state. A word that is not known is shown as it is.
export function friendlyState(state: string) {
  return STATE_WORDS[state] ?? state;
}

// Turns the order in which a sensor moved into a short word for the evidence table.
export function orderWord(order: number | null) {
  if (order === null) return "Steady";
  if (order === 1) return "1st";
  if (order === 2) return "2nd";
  if (order === 3) return "3rd";
  return order + "th";
}

// Writes minutes the way the game talks about them: "10 minutes", "2 hours" or "1 hour 30 minutes".
export function showMinutes(minutes: number) {
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  const parts = [];
  if (hours > 0) parts.push(hours + (hours === 1 ? " hour" : " hours"));
  if (rest > 0) parts.push(rest + (rest === 1 ? " minute" : " minutes"));
  return parts.join(" ");
}

// Turns minutes after midnight into a clock time like 2:00 AM.
export function clockText(minutes: number) {
  const whole = Math.floor(minutes);
  const hour = Math.floor(whole / 60) % 24;
  return (hour % 12 || 12) + ":" + String(whole % 60).padStart(2, "0") + " " + (hour < 12 ? "AM" : "PM");
}
