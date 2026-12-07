// Draws a tiny line of the readings, so the shape of a change can be seen in the evidence table.
// The line is centred on the normal value. A sensor that stayed normal gives a nearly flat line,
// and a sensor that moved a lot gives a clear slope.
const WIDTH = 90;
const HEIGHT = 30;

export function Sparkline({ values, normal, state }: { values: number[]; normal: number; state: string }) {
  // The height shows at least 10 percent of the normal value on each side, so small noise does not look like a change.
  const biggestChange = Math.max(...values.map((value) => Math.abs(value - normal)));
  const half = Math.max(biggestChange, normal * 0.1);

  const points = values
    .map((value, index) => {
      const x = (index / (values.length - 1)) * (WIDTH - 4) + 2;
      const y = HEIGHT / 2 - ((value - normal) / half) * (HEIGHT / 2 - 3);
      return x + "," + y;
    })
    .join(" ");

  return (
    <svg viewBox={"0 0 " + WIDTH + " " + HEIGHT} className={"sparkline spark-" + state} aria-hidden="true">
      <polyline points={points} fill="none" />
    </svg>
  );
}
