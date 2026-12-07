// A drawing of a night radio. The dispatcher's message is typed onto its display, one character at a time.
import { useEffect, useRef, useState } from "react";

type RadioProps = {
  lines: string[];
  onDone?: () => void;
};

// The time between two characters, and the pause at the end of a line.
const TYPE_DELAY = 24;
const LINE_PAUSE = 420;

// The screen has room for this many lines. Older lines scroll away when a longer message is typed.
const MAX_LINES = 5;

export function Radio({ lines, onDone }: RadioProps) {
  // The line that is being typed and how many characters of it are shown.
  const [line, setLine] = useState(0);
  const [chars, setChars] = useState(0);

  // Set when the player skips the typing, so the timer stops writing characters.
  const skipped = useRef(false);

  // Tells the screen once that the whole message is shown.
  const done = line === lines.length - 1 && chars >= lines[lines.length - 1].length;
  useEffect(() => {
    if (done && onDone) onDone();
  }, [done]);

  // People who asked for less motion see the whole message at once.
  useEffect(() => {
    const noMatchMedia = typeof window.matchMedia !== "function";
    if (noMatchMedia || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      setLine(lines.length - 1);
      setChars(lines[lines.length - 1].length);
      return;
    }

    // Types the next character, or moves on to the next line after a short pause.
    let timer: ReturnType<typeof setTimeout>;
    let currentLine = 0;
    let currentChars = 0;
    function step() {
      if (skipped.current) return;
      if (currentChars < lines[currentLine].length) {
        currentChars += 1;
        setChars(currentChars);
        timer = setTimeout(step, TYPE_DELAY);
      } else if (currentLine < lines.length - 1) {
        currentLine += 1;
        currentChars = 0;
        setLine(currentLine);
        setChars(0);
        timer = setTimeout(step, LINE_PAUSE);
      }
    }
    setLine(0);
    setChars(0);
    timer = setTimeout(step, 700);
    return () => clearTimeout(timer);
  }, [lines]);

  // Clicking the display shows the whole message right away, for people who have read it before.
  function skip() {
    skipped.current = true;
    setLine(lines.length - 1);
    setChars(lines[lines.length - 1].length);
  }

  return (
    <div className="radio">
      <svg viewBox="0 0 640 420" className="radio-art" aria-hidden="true">
        {/* The antenna, with a small light on top. */}
        <line x1="520" y1="70" x2="580" y2="8" className="radio-antenna" />
        <circle cx="581" cy="8" r="5" className="radio-light" />
        {/* The body of the radio. */}
        <rect x="20" y="60" width="600" height="340" rx="26" className="radio-body" />
        <rect x="34" y="74" width="572" height="312" rx="18" className="radio-inner" />
        {/* The speaker, drawn as slots. */}
        {[0, 1, 2, 3, 4, 5, 6, 7, 8, 9].map((slot) => (
          <line key={slot} x1="60" x2="190" y1={140 + slot * 20} y2={140 + slot * 20} className="radio-slot" />
        ))}
        {/* The two dials at the bottom, with small marks around them. */}
        <circle cx="470" cy="345" r="26" className="radio-dial" />
        <line x1="470" y1="345" x2="484" y2="328" className="radio-pointer" />
        <circle cx="550" cy="345" r="26" className="radio-dial" />
        <line x1="550" y1="345" x2="536" y2="328" className="radio-pointer" />
        {[0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11].map((mark) => (
          <line key={mark} x1={230 + mark * 14} x2={230 + mark * 14} y1="338" y2={mark % 4 === 0 ? 358 : 350} className="radio-mark" />
        ))}
      </svg>
      <div
        className="radio-screen"
        role="log"
        aria-label="Message from dispatch"
        tabIndex={0}
        onClick={skip}
        onKeyDown={(event) => {
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            skip();
          }
        }}
        title="Click or press Enter to show the whole message"
      >
        {lines.slice(Math.max(0, line + 1 - MAX_LINES), line + 1).map((text, position) => {
          const index = Math.max(0, line + 1 - MAX_LINES) + position;
          return (
            <p key={index} className="radio-line">
              {index < line ? text : text.slice(0, chars)}
              {index === line && <span className="radio-cursor" aria-hidden="true" />}
            </p>
          );
        })}
      </div>
    </div>
  );
}
