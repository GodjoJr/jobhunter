import { useEffect, useState } from "react";

type Health = { status: string; database: boolean };

export default function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    fetch("/api/health")
      .then((r) => r.json())
      .then(setHealth)
      .catch(() => setError(true));
  }, []);

  const label = error ? "API injoignable" : !health ? "Vérification…" : health.database ? "API et base OK" : "Base indisponible";
  const ok = health?.database && !error;

  return (
    <main className="min-h-screen bg-slate-50 p-8 text-slate-900">
      <h1 className="text-2xl font-semibold">JobHunter</h1>
      <p className="mt-4">
        État : <span className={ok ? "text-green-700" : "text-amber-700"}>{label}</span>
      </p>
    </main>
  );
}
