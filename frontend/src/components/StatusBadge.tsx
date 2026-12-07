// Shows a state as a small label in plain words. The word is always shown too, so colour is never the only signal.
import { friendlyState } from "../plain";

export function StatusBadge({ state }: { state: string }) {
  return <span className={"badge badge-" + state}>{friendlyState(state)}</span>;
}
