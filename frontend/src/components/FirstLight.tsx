// Shown when the clock reaches 6:00 AM while the player is still working. The night is over and nothing more can be done.
// A sun rises over the horizon while the sky changes from night to morning colours.
type FirstLightProps = {
  onContinue: () => void;
};

export function FirstLight({ onContinue }: FirstLightProps) {
  return (
    <section className="first-light" aria-live="assertive">
      <div className="dawn-wash" aria-hidden="true" />
      <div className="sunrise" aria-hidden="true">
        <svg viewBox="0 0 400 400" className="sun-art">
          {/* The glow around the sun, then the rays, then the sun itself. */}
          <defs>
            <radialGradient id="sun-glow" cx="50%" cy="50%" r="50%">
              <stop offset="0%" stopColor="#ffe3b0" stopOpacity="0.95" />
              <stop offset="45%" stopColor="#ffb36b" stopOpacity="0.45" />
              <stop offset="100%" stopColor="#ff6b5e" stopOpacity="0" />
            </radialGradient>
            <linearGradient id="sun-body" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#fff7e0" />
              <stop offset="100%" stopColor="#ffb36b" />
            </linearGradient>
          </defs>
          <circle cx="200" cy="200" r="200" fill="url(#sun-glow)" />
          {[0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11].map((ray) => (
            <line key={ray} x1="200" y1="62" x2="200" y2="30" className="sun-ray" transform={"rotate(" + ray * 30 + " 200 200)"} />
          ))}
          <circle cx="200" cy="200" r="78" fill="url(#sun-body)" />
        </svg>
      </div>
      <div className="first-light-text">
        <h1>First Light</h1>
        <p>The night is over. Any aircraft that is not cleared will not fly today.</p>
        <button className="big-button" onClick={onContinue}>
          View Morning Report
        </button>
      </div>
    </section>
  );
}
