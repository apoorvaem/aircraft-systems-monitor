// The night clock. It ticks while a case is open and shows how far the night has gone, from 2:00 AM to first light at 6:00 AM.
import { useEffect, useState } from "react";

import { ClockView } from "../api";
import { clockText } from "../plain";

// The back end counts at most two real minutes of waiting, so the screen does the same.
const IDLE_LIMIT_SECONDS = 120;

type ClockProps = {
  clock: ClockView;
  notice: string;
  onDawn: () => void;
};

export function Clock({ clock, notice, onDawn }: ClockProps) {
  // The moment the clock was received. The time on screen is worked out from it.
  const [receivedAt, setReceivedAt] = useState(Date.now());
  const [now, setNow] = useState(Date.now());

  useEffect(() => {
    setReceivedAt(Date.now());
    setNow(Date.now());
  }, [clock]);

  useEffect(() => {
    if (!clock.running) return;
    const timer = setInterval(() => setNow(Date.now()), 250);
    return () => clearInterval(timer);
  }, [clock.running]);

  const seconds = clock.running ? Math.min((now - receivedAt) / 1000, IDLE_LIMIT_SECONDS) : 0;
  const minutes = clock.minutes + seconds * clock.minutes_per_second;
  const share = Math.min(1, Math.max(0, (minutes - clock.start) / (clock.dawn - clock.start)));
  const late = minutes >= clock.dawn;

  // When the clock reaches first light the app is told once, so it can end the night.
  useEffect(() => {
    if (late) onDawn();
  }, [late]);

  return (
    <div className={notice !== "" ? "clock clock-hit" : "clock"}>
      <div className="clock-face">
        <span className="clock-label">
          Night clock<span className="clock-state">{clock.running ? "running" : "paused"}</span>
        </span>
        <span className={late ? "clock-time clock-late" : "clock-time"} aria-label={"Clock " + clockText(minutes)}>
          {clockText(minutes)}
        </span>
      </div>
      <div className="dawn-bar" role="img" aria-label={late ? "First light has passed" : "Night until first light at 6:00 AM"}>
        <div className="dawn-fill" style={{ width: share * 100 + "%" }} />
      </div>
      <p className="clock-notice" role="status">
        {notice}
      </p>
    </div>
  );
}
