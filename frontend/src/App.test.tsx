import { render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import App from "./App";

afterEach(() => vi.restoreAllMocks());

test("affiche l'état OK quand l'API répond", async () => {
  vi.spyOn(globalThis, "fetch").mockResolvedValue(
    new Response(JSON.stringify({ status: "ok", database: true })),
  );
  render(<App />);
  expect(await screen.findByText("API et base OK")).toBeInTheDocument();
});

test("affiche une erreur si l'API est injoignable", async () => {
  vi.spyOn(globalThis, "fetch").mockRejectedValue(new Error("down"));
  render(<App />);
  expect(await screen.findByText("API injoignable")).toBeInTheDocument();
});
