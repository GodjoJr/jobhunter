import { useEffect, useState } from "react";
import { api, CONTRACT_LABELS, formatCommute, formatDate, formatSalary, REMOTE_LABELS, sourceLabel, STATUS_LABELS, type OfferPage } from "./api";

const PAGE_SIZE = 25;
const input = "rounded border border-slate-300 px-2 py-1 text-sm";

export default function OfferList({ onOpen }: { onOpen: (id: string) => void }) {
  const [filters, setFilters] = useState({ q: "", prefilter: "retenue", status: "active", contract: "", remote: "", department: "", sort: "recent" });
  const [page, setPage] = useState(1);
  const [data, setData] = useState<OfferPage | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const params: Record<string, string> = { page: String(page), page_size: String(PAGE_SIZE) };
    for (const [k, v] of Object.entries(filters)) if (v) params[k] = v;
    const t = setTimeout(() => {
      api.list(params).then((d) => { setData(d); setError(null); }).catch((e) => setError(e.message));
    }, 250);
    return () => clearTimeout(t);
  }, [filters, page]);

  const set = (k: keyof typeof filters) => (e: { target: { value: string } }) => {
    setFilters({ ...filters, [k]: e.target.value });
    setPage(1);
  };
  const pages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1;

  return (
    <section>
      <div className="mb-4 flex flex-wrap gap-2">
        <input className={input} placeholder="Titre ou entreprise" value={filters.q} onChange={set("q")} aria-label="Recherche" />
        <select className={input} value={filters.prefilter} onChange={set("prefilter")} aria-label="Tri automatique">
          <option value="retenue">Retenues</option>
          <option value="rejetee">Écartées</option>
          <option value="">Retenues et écartées</option>
        </select>
        <select className={input} value={filters.status} onChange={set("status")} aria-label="Statut">
          <option value="">Tous statuts</option>
          {Object.entries(STATUS_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>
        <select className={input} value={filters.contract} onChange={set("contract")} aria-label="Contrat">
          <option value="">Tous contrats</option>
          {Object.entries(CONTRACT_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>
        <select className={input} value={filters.remote} onChange={set("remote")} aria-label="Télétravail">
          <option value="">Tout télétravail</option>
          {Object.entries(REMOTE_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>
        <input className={`${input} w-20`} placeholder="Dépt" value={filters.department} onChange={set("department")} aria-label="Département" maxLength={3} />
        <select className={input} value={filters.sort} onChange={set("sort")} aria-label="Tri">
          <option value="recent">Plus récentes</option>
          <option value="published">Date de publication</option>
          <option value="salary">Salaire</option>
          <option value="commute">Trajet le plus court</option>
        </select>
      </div>

      {error && <p className="text-red-700">Erreur : {error}</p>}
      {data && data.total === 0 && <p className="text-slate-600">Aucune offre. Ajoutez-en une avec « + Ajouter une offre ».</p>}
      {data && data.total > 0 && (
        <>
          <p className="mb-2 text-sm text-slate-600">{data.total} offre(s)</p>
          <table className="w-full border-collapse bg-white text-sm">
            <thead>
              <tr className="border-b text-left">
                <th className="p-2">Poste</th><th className="p-2">Entreprise</th><th className="p-2">Lieu</th>
                <th className="p-2">Contrat</th><th className="p-2">Télétravail</th><th className="p-2">Salaire</th><th className="p-2">Trajet</th><th className="p-2">Source</th><th className="p-2">Ajoutée</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((o) => (
                <tr key={o.id} className="cursor-pointer border-b hover:bg-slate-100" onClick={() => onOpen(o.id)}>
                  <td className="p-2 font-medium text-blue-800">
                    {o.title_raw}
                    {o.duplicate_count > 0 && <span className="ml-2 rounded bg-slate-200 px-1 text-xs text-slate-700">+{o.duplicate_count} doublon(s)</span>}
                    {o.prefilter_reasons.length > 0 && (
                      <div className={`text-xs font-normal ${o.prefilter === "rejetee" ? "text-red-700" : "text-slate-500"}`}>{o.prefilter_reasons.join(" · ")}</div>
                    )}
                  </td>
                  <td className="p-2">{o.company_raw ?? "—"}</td>
                  <td className="p-2">{o.city ?? "—"}{o.department ? ` (${o.department})` : ""}</td>
                  <td className="p-2">{CONTRACT_LABELS[o.contract]}</td>
                  <td className="p-2">{REMOTE_LABELS[o.remote]}</td>
                  <td className="p-2">{formatSalary(o)}</td>
                  <td className="p-2">{formatCommute(o.commute_minutes)}</td>
                  <td className="p-2">{o.sources.map(sourceLabel).join(", ")}</td>
                  <td className="p-2">{formatDate(o.collected_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="mt-3 flex items-center gap-3 text-sm">
            <button className="rounded border px-2 py-1 disabled:opacity-40" disabled={page <= 1} onClick={() => setPage(page - 1)}>← Précédent</button>
            <span>Page {page} / {pages}</span>
            <button className="rounded border px-2 py-1 disabled:opacity-40" disabled={page >= pages} onClick={() => setPage(page + 1)}>Suivant →</button>
          </div>
        </>
      )}
    </section>
  );
}
