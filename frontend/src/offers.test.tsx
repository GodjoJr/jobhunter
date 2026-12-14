import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { formatSalary } from "./api";
import OfferForm from "./OfferForm";
import OfferList from "./OfferList";
import OfferView from "./OfferView";

afterEach(() => vi.restoreAllMocks());

const offer = {
  id: "11111111-1111-1111-1111-111111111111",
  title_raw: "Développeur PHP", title_family: "backend", company_raw: "Acme",
  city: "Paris", department: "75", remote: "hybride", contract: "cdi",
  salary_min: 45000, salary_max: 55000, salary_period: "annuel",
  published_at: null, collected_at: "2026-12-14T10:00:00Z", status: "active", prefilter: "retenue", prefilter_reasons: ["contrat non précisé"], commute_minutes: 75, sources: ["manuel"], duplicate_count: 2,
};
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });

test("formatSalary", () => {
  expect(formatSalary(offer)).toBe("45 k€ – 55 k€/an");
  expect(formatSalary({ salary_min: 3500, salary_max: 3500, salary_period: "mensuel" })).toBe("3,5 k€/mois");
  expect(formatSalary({ salary_min: 500, salary_max: 500, salary_period: "journalier" })).toBe("500 €/jour");
  expect(formatSalary({ salary_min: null, salary_max: null, salary_period: null })).toBe("—");
});

test("la liste affiche les offres et transmet les filtres", async () => {
  const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(json({ items: [offer], total: 1, page: 1, page_size: 25 }));
  const onOpen = vi.fn();
  render(<OfferList onOpen={onOpen} />);
  fireEvent.click(await screen.findByText("Développeur PHP"));
  expect(onOpen).toHaveBeenCalledWith(offer.id);
  expect(screen.getByRole("cell", { name: "Hybride" })).toBeInTheDocument();
  expect(screen.getByText("+2 doublon(s)")).toBeInTheDocument();
  expect(screen.getByText("contrat non précisé")).toBeInTheDocument();
  expect(screen.getByText("1 h 15")).toBeInTheDocument();
  expect(String(fetchMock.mock.calls[0][0])).toContain("prefilter=retenue");

  fireEvent.change(screen.getByLabelText("Contrat"), { target: { value: "cdi" } });
  await waitFor(() => expect(String(fetchMock.mock.calls.at(-1)![0])).toContain("contract=cdi"));
});

test("le formulaire envoie l'offre et signale un doublon", async () => {
  const fetchMock = vi.spyOn(globalThis, "fetch")
    .mockResolvedValueOnce(json({ ...offer, description: "x" }, 201))
    .mockResolvedValueOnce(json({ detail: { message: "Offre déjà enregistrée", offer_id: "dup-id" } }, 409));
  const onCreated = vi.fn();
  render(<OfferForm onCreated={onCreated} onCancel={() => {}} />);
  fireEvent.change(screen.getByLabelText(/Intitulé/), { target: { value: "Développeur PHP" } });
  fireEvent.change(screen.getByLabelText(/Description/), { target: { value: "Une description assez longue." } });
  fireEvent.click(screen.getByText("Enregistrer"));
  await waitFor(() => expect(onCreated).toHaveBeenCalledWith(offer.id));
  const sent = JSON.parse(fetchMock.mock.calls[0][1]!.body as string);
  expect(sent).toEqual({ title: "Développeur PHP", description: "Une description assez longue." });

  fireEvent.click(screen.getByText("Enregistrer"));
  fireEvent.click(await screen.findByText("Voir l'offre existante"));
  expect(onCreated).toHaveBeenLastCalledWith("dup-id");
});

test("la fiche permet d'archiver", async () => {
  const detail = { ...offer, description: "Texte", location_raw: "Paris", postcode: "75011", original_url: "https://x.fr", apply_url: null, updated_at: "", dedup_group_id: null, duplicates: [] };
  const fetchMock = vi.spyOn(globalThis, "fetch")
    .mockResolvedValueOnce(json(detail))
    .mockResolvedValueOnce(json({ ...detail, status: "archivee" }));
  render(<OfferView id={offer.id} onBack={() => {}} onOpen={() => {}} />);
  fireEvent.click(await screen.findByText("Archiver"));
  expect(await screen.findByText("Réactiver")).toBeInTheDocument();
  expect(fetchMock.mock.calls[1][1]!.method).toBe("PATCH");
});

test("la fiche affiche les doublons et permet de les séparer", async () => {
  const dup = { id: "d1", title_raw: "Dev PHP (H/F)", company_raw: "Acme", city: "Paris", sources: ["france_travail"], is_master: false };
  const detail = { ...offer, description: "Texte", location_raw: null, postcode: null, original_url: null, apply_url: null, updated_at: "", dedup_group_id: "g1", duplicates: [dup] };
  const fetchMock = vi.spyOn(globalThis, "fetch")
    .mockResolvedValueOnce(json(detail))
    .mockResolvedValueOnce(new Response(null, { status: 204 }))
    .mockResolvedValueOnce(json({ ...detail, dedup_group_id: null, duplicates: [] }));
  render(<OfferView id={offer.id} onBack={() => {}} onOpen={() => {}} />);
  expect(await screen.findByText(/France Travail/)).toBeInTheDocument();
  fireEvent.click(screen.getByText("Séparer"));
  await waitFor(() => expect(screen.queryByText("Séparer")).not.toBeInTheDocument());
  expect(String(fetchMock.mock.calls[1][0])).toBe("/api/dedup-groups/g1/split");
});

test("entreprises suivies : liste, désactivation, ajout", async () => {
  const { default: Companies } = await import("./Companies");
  const c = { id: "c1", company_name: "Acme", company_normalized: "acme", ats: "lever", board_slug: "acme", enabled: true, origin: "liste_depart", discovered_at: "", last_checked_at: null, offers: 3 };
  const fetchMock = vi.spyOn(globalThis, "fetch")
    .mockResolvedValueOnce(json([c]))
    .mockResolvedValueOnce(json({ ...c, enabled: false }))
    .mockResolvedValueOnce(json({ detail: "Aucun job board Greenhouse, Lever ou Ashby trouvé pour « Zzz »" }, 404));
  render(<Companies />);
  fireEvent.click(await screen.findByLabelText("Suivre Acme"));
  await waitFor(() => expect(screen.getByText("0 suivie(s) sur 1")).toBeInTheDocument());
  expect(JSON.parse(fetchMock.mock.calls[1][1]!.body as string)).toEqual({ enabled: false });
  fireEvent.change(screen.getByLabelText("Nom de l'entreprise"), { target: { value: "Zzz" } });
  fireEvent.click(screen.getByText("Ajouter"));
  expect(await screen.findByText(/Aucun job board/)).toBeInTheDocument();
});
