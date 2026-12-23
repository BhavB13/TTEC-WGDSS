import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach, vi } from "vitest";

// Charts need a canvas, which the test browser does not have.
vi.mock("react-chartjs-2", () => ({
  Line: ({ "aria-label": label }: { "aria-label": string }) => <div role="img" aria-label={label} />,
}));

afterEach(() => {
  cleanup();
  localStorage.clear();
  window.location.hash = "";
});
