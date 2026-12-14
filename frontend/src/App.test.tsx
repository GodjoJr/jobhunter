import { render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import App from "./App";

afterEach(() => vi.restoreAllMocks());

const empty = { items: [], total: 0, page: 1, page_size: 25 };

test("affiche l'état OK quand l'API répond", async () => {
  vi.spyOn(globalThis, "fetch").mockImplementation(async (url) =>
    new Response(JSON.stringify(String(url).includes("health") ? { status: "ok", database: true } : empty)),
  );
  render(<App />);
  expect(await screen.findByText("API et base OK")).toBeInTheDocument();
  expect(await screen.findByText(/Aucune offre/)).toBeInTheDocument();
});

test("affiche une erreur si l'API est injoignable", async () => {
  vi.spyOn(globalThis, "fetch").mockRejectedValue(new Error("down"));
  render(<App />);
  expect(await screen.findByText("API injoignable")).toBeInTheDocument();
});
