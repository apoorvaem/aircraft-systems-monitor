// Adds extra checks like toBeInTheDocument to the tests and clears the page after each test.
import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

afterEach(() => {
  cleanup();
});

// jsdom does not implement scrolling, so the page that scrolls to the top when it changes uses this empty version in the tests.
window.scrollTo = () => {};
