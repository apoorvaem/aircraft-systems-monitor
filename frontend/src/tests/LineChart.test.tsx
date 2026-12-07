// Tests for the chart.
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { LineChart } from "../components/LineChart";

describe("LineChart", () => {
  // With no values the chart should say so and not draw anything.
  it("shows a message when there are no readings", () => {
    render(<LineChart values={[]} label="Engine temperature" />);
    expect(screen.getByText("No readings yet.")).toBeInTheDocument();
  });

  // The line should have one point for each value.
  it("draws one point for each value", () => {
    render(<LineChart values={[70, 72, 75, 80]} label="Engine temperature" />);
    const line = screen.getByRole("img", { name: "Engine temperature" }).querySelector("polyline");
    expect(line?.getAttribute("points")?.split(" ")).toHaveLength(4);
  });

  // The warning and critical lines should only be drawn when limits are given.
  it("draws the limit lines only when limits are given", () => {
    const { container, rerender } = render(<LineChart values={[1, 2]} label="x" />);
    expect(container.querySelectorAll("line")).toHaveLength(0);
    rerender(<LineChart values={[1, 2]} label="x" warnLimit={5} critLimit={8} />);
    expect(container.querySelectorAll("line")).toHaveLength(2);
  });

  // A higher value should be drawn higher on the screen, which means a smaller y number.
  it("draws higher values higher up", () => {
    render(<LineChart values={[10, 20]} label="x" />);
    const points = screen.getByRole("img").querySelector("polyline")!.getAttribute("points")!.split(" ");
    const firstY = Number(points[0].split(",")[1]);
    const secondY = Number(points[1].split(",")[1]);
    expect(secondY).toBeLessThan(firstY);
  });
});
