// Draws a line chart from a list of numbers. It is written by hand with SVG so no chart library is needed.
// warnLimit and critLimit are optional lines that show where the alerts start.
type LineChartProps = {
  values: number[];
  label: string;
  warnLimit?: number | null;
  critLimit?: number | null;
  flightSteps?: number;
};

const WIDTH = 640;
const HEIGHT = 240;
const LEFT = 48;
const PADDING = 16;

export function LineChart({ values, label, warnLimit, critLimit, flightSteps }: LineChartProps) {
  if (values.length === 0) {
    return <p className="muted">No readings yet.</p>;
  }

  // The limits are included when the highest and lowest values are worked out, so the lines are always visible.
  const allNumbers = [...values];
  if (warnLimit != null) allNumbers.push(warnLimit);
  if (critLimit != null) allNumbers.push(critLimit);
  const lowest = Math.min(...allNumbers);
  const highest = Math.max(...allNumbers);
  const range = highest - lowest || 1;

  // Turns a value into a height on the chart. A higher value is higher on the screen.
  const getY = (value: number) => HEIGHT - PADDING - 8 - ((value - lowest) / range) * (HEIGHT - 2 * PADDING - 8);

  // Turns the position of a value in the list into a place from left to right.
  const getX = (index: number) => LEFT + (values.length === 1 ? 0 : (index / (values.length - 1)) * (WIDTH - LEFT - PADDING));

  const points = values.map((value, index) => getX(index) + "," + getY(value)).join(" ");
  const lastIndex = values.length - 1;

  return (
    <svg viewBox={"0 0 " + WIDTH + " " + HEIGHT} role="img" aria-label={label} className="chart">
      {/* The lowest and highest values are written on the left, so the size of the chart can be understood. */}
      <text x={LEFT - 6} y={getY(highest) + 4} textAnchor="end" className="chart-axis">
        {Math.round(highest * 10) / 10}
      </text>
      <text x={LEFT - 6} y={getY(lowest) + 4} textAnchor="end" className="chart-axis">
        {Math.round(lowest * 10) / 10}
      </text>

      {warnLimit != null && (
        <g>
          <line x1={LEFT} x2={WIDTH - PADDING} y1={getY(warnLimit)} y2={getY(warnLimit)} className="limit-warning" />
          <text x={LEFT + 4} y={getY(warnLimit) - 4} className="chart-axis">
            Check Soon
          </text>
        </g>
      )}
      {critLimit != null && (
        <g>
          <line x1={LEFT} x2={WIDTH - PADDING} y1={getY(critLimit)} y2={getY(critLimit)} className="limit-critical" />
          <text x={LEFT + 4} y={getY(critLimit) - 4} className="chart-axis">
            Act Now
          </text>
        </g>
      )}

      {/* The first readings were recorded on the last flight. Everything after the dotted line comes from ground tests in the hangar. */}
      {flightSteps != null && values.length > flightSteps && (
        <g>
          <line x1={getX(flightSteps - 1)} x2={getX(flightSteps - 1)} y1={PADDING} y2={HEIGHT - PADDING - 8} className="chart-divider" />
          <text x={getX(flightSteps - 1) + 6} y={PADDING + 4} textAnchor="start" className="chart-axis">
            Ground Tests
          </text>
        </g>
      )}

      <polyline points={points} fill="none" className="chart-line" />
      <circle cx={getX(lastIndex)} cy={getY(values[lastIndex])} r={4.5} className="chart-dot" />
    </svg>
  );
}
