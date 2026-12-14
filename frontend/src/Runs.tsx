import { useEffect, useState } from "react";
import { api, type Run } from "./api";

const STATE: Record<string, string> = {
  success: "Réussie", partial: "Partielle", failed: "Échec", running: "En cours", requested: "Demandée", quota_reached: "Quota atteint",
};
const STATS: [string, string][] = [
  ["fetched", "reçues"], ["created", "nouvelles"], ["grouped", "regroupées"], ["merged", "doublons exacts"],
  ["updated", "mises à jour"], ["unchanged", "inchangées"], ["expired", "expirées"], ["out_of_zone", "hors IDF ignorées"],
  ["computed", "trajets calculés"], ["no_route", "sans itinéraire"], ["offers_updated", "offres mises à jour"], ["errors", "erreurs"],
];

export default function Runs() {
  const [runs, setRuns] = useState<Run[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { api.runs().then(setRuns).catch((e) => setError(e.message)); }, []);

  return (
    <section>
      <h2 className="mb-2 text-lg font-semibold">Historique des collectes</h2>
      <p className="mb-4 text-sm text-slate-600">
        Lancer une collecte depuis un terminal : <code className="rounded bg-slate-200 px-1">make collect</code>
      </p>
      {error && <p className="text-red-700">Erreur : {error}</p>}
      {runs?.length === 0 && <p className="text-slate-600">Aucune collecte pour l'instant.</p>}
      {runs && runs.length > 0 && (
        <table className="w-full border-collapse bg-white text-sm">
          <thead><tr className="border-b text-left"><th className="p-2">Début</th><th className="p-2">Source</th><th className="p-2">État</th><th className="p-2">Résultat</th></tr></thead>
          <tbody>
            {runs.map((r) => (
              <tr key={r.id} className="border-b align-top">
                <td className="p-2">{new Date(r.started_at).toLocaleString("fr-FR")}</td>
                <td className="p-2">{r.steps.join(", ").replace("collect:", "").replace("commute", "trajets (PRIM)")}</td>
                <td className={`p-2 ${r.state === "success" ? "text-green-700" : r.state === "failed" ? "text-red-700" : "text-amber-700"}`}>{STATE[r.state] ?? r.state}</td>
                <td className="p-2">
                  {STATS.filter(([k]) => r.stats[k]).map(([k, l]) => `${r.stats[k]} ${l}`).join(" · ") || "—"}
                  {r.errors.map((e, i) => <div key={i} className="text-red-700">{e}</div>)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
