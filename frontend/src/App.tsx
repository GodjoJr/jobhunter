import { useEffect, useState } from "react";
import OfferForm from "./OfferForm";
import OfferList from "./OfferList";
import OfferView from "./OfferView";
import Runs from "./Runs";
import Companies from "./Companies";

type Health = { status: string; database: boolean };

/** Navigation par hash : #/ (liste), #/new, #/offers/<id> */
function useHashRoute() {
  const [hash, setHash] = useState(window.location.hash);
  useEffect(() => {
    const on = () => setHash(window.location.hash);
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  return [hash.replace(/^#/, "") || "/", (to: string) => { window.location.hash = to; }] as const;
}

export default function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [error, setError] = useState(false);
  const [route, go] = useHashRoute();

  useEffect(() => {
    fetch("/api/health").then((r) => r.json()).then(setHealth).catch(() => setError(true));
  }, []);

  const label = error ? "API injoignable" : !health ? "Vérification…" : health.database ? "API et base OK" : "Base indisponible";
  const ok = health?.database && !error;
  const offerId = route.match(/^\/offers\/([\w-]+)$/)?.[1];

  return (
    <main className="min-h-screen bg-slate-50 p-6 text-slate-900">
      <header className="mb-6 flex items-center gap-4">
        <h1 className="cursor-pointer text-2xl font-semibold" onClick={() => go("/")}>JobHunter</h1>
        <button className="rounded bg-blue-700 px-3 py-1 text-sm text-white" onClick={() => go("/new")}>+ Ajouter une offre</button>
        <button className="text-sm text-blue-800" onClick={() => go("/companies")}>Entreprises suivies</button>
        <button className="text-sm text-blue-800" onClick={() => go("/runs")}>Collectes</button>
        <span className={`ml-auto text-sm ${ok ? "text-green-700" : "text-amber-700"}`}>{label}</span>
      </header>
      {route === "/new" ? (
        <OfferForm onCreated={(id) => go(`/offers/${id}`)} onCancel={() => go("/")} />
      ) : route === "/companies" ? (
        <Companies />
      ) : route === "/runs" ? (
        <Runs />
      ) : offerId ? (
        <OfferView id={offerId} onBack={() => go("/")} onOpen={(id) => go(`/offers/${id}`)} />
      ) : (
        <OfferList onOpen={(id) => go(`/offers/${id}`)} />
      )}
    </main>
  );
}
