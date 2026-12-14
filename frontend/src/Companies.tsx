import { useEffect, useState, type FormEvent } from "react";
import { api, formatDate, sourceLabel, type AtsCompany } from "./api";

const ORIGIN: Record<string, string> = { liste_depart: "Liste de départ", decouverte: "Découverte", manuel: "Ajout manuel" };

export default function Companies() {
  const [rows, setRows] = useState<AtsCompany[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = () => api.companies().then(setRows).catch((e) => setError(e.message));
  useEffect(() => { load(); }, []);

  const toggle = (c: AtsCompany) =>
    api.setCompanyEnabled(c.id, !c.enabled).then((u) => setRows((r) => r!.map((x) => (x.id === u.id ? u : x)))).catch((e) => setError(e.message));

  async function add(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const name = String(new FormData(form).get("name") ?? "").trim();
    if (!name) return;
    setBusy(true); setError(null); setMessage(null);
    try {
      const found = await api.addCompany(name);
      setMessage(`${name} : ${found.map((c) => `${sourceLabel(c.ats)} (${c.board_slug})`).join(", ")} — offres récupérées à la prochaine collecte.`);
      form.reset();
      load();
    } catch (err) { setError(err instanceof Error ? err.message : String(err)); }
    finally { setBusy(false); }
  }

  const active = rows?.filter((c) => c.enabled).length ?? 0;
  return (
    <section>
      <h2 className="mb-2 text-lg font-semibold">Entreprises suivies</h2>
      <p className="mb-4 text-sm text-slate-600">
        Sites carrière (Greenhouse, Lever, Ashby) lus à chaque collecte. Les entreprises repérées dans les offres sont ajoutées automatiquement.
      </p>
      <form onSubmit={add} className="mb-4 flex gap-2">
        <input name="name" placeholder="Nom de l'entreprise" className="rounded border border-slate-300 px-2 py-1 text-sm" aria-label="Nom de l'entreprise" />
        <button disabled={busy} className="rounded bg-blue-700 px-3 py-1 text-sm text-white disabled:opacity-50">{busy ? "Recherche…" : "Ajouter"}</button>
      </form>
      {message && <p className="mb-2 text-sm text-green-700">{message}</p>}
      {error && <p className="mb-2 text-sm text-red-700">{error}</p>}
      {rows?.length === 0 && <p className="text-slate-600">Aucune entreprise suivie. Lancez <code>make discover</code>.</p>}
      {rows && rows.length > 0 && (
        <>
          <p className="mb-2 text-sm text-slate-600">{active} suivie(s) sur {rows.length}</p>
          <table className="w-full border-collapse bg-white text-sm">
            <thead><tr className="border-b text-left"><th className="p-2">Entreprise</th><th className="p-2">Site carrière</th><th className="p-2">Origine</th><th className="p-2">Offres</th><th className="p-2">Dernière lecture</th><th className="p-2">Suivie</th></tr></thead>
            <tbody>
              {rows.map((c) => (
                <tr key={c.id} className={`border-b ${c.enabled ? "" : "text-slate-400"}`}>
                  <td className="p-2">{c.company_name ?? c.company_normalized}</td>
                  <td className="p-2">{sourceLabel(c.ats)} · {c.board_slug}</td>
                  <td className="p-2">{ORIGIN[c.origin] ?? c.origin}</td>
                  <td className="p-2">{c.offers}</td>
                  <td className="p-2">{formatDate(c.last_checked_at)}</td>
                  <td className="p-2"><input type="checkbox" checked={c.enabled} onChange={() => toggle(c)} aria-label={`Suivre ${c.company_name ?? c.company_normalized}`} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </section>
  );
}
