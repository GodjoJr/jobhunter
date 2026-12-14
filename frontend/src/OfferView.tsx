import { useEffect, useState } from "react";
import { api, CONTRACT_LABELS, formatCommute, formatDate, formatSalary, REMOTE_LABELS, sourceLabel, STATUS_LABELS, type OfferDetail } from "./api";

export default function OfferView({ id, onBack, onOpen }: { id: string; onBack: () => void; onOpen: (id: string) => void }) {
  const [offer, setOffer] = useState<OfferDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = () => api.get(id).then(setOffer).catch((e) => setError(e.message));
  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  const split = (offerId: string) =>
    offer?.dedup_group_id && api.split(offer.dedup_group_id, offerId).then(load).catch((e) => setError(e.message));

  const toggleArchive = () =>
    offer && api.setStatus(offer.id, offer.status === "archivee" ? "active" : "archivee").then(setOffer).catch((e) => setError(e.message));

  return (
    <section>
      <button className="mb-4 text-sm text-blue-800" onClick={onBack}>← Retour à la liste</button>
      {error && <p className="text-red-700">Erreur : {error}</p>}
      {offer && (
        <article className="rounded border bg-white p-4">
          <h2 className="text-xl font-semibold">{offer.title_raw}</h2>
          <p className="text-slate-700">{offer.company_raw ?? "Entreprise non précisée"}</p>
          <dl className="mt-3 grid grid-cols-[max-content_1fr] gap-x-4 gap-y-1 text-sm">
            <dt className="text-slate-500">Lieu</dt><dd>{offer.location_raw ?? "—"}{offer.postcode && !offer.location_raw?.includes(offer.postcode) ? ` · ${offer.postcode}` : ""}</dd>
            <dt className="text-slate-500">Contrat</dt><dd>{CONTRACT_LABELS[offer.contract]}</dd>
            <dt className="text-slate-500">Télétravail</dt><dd>{REMOTE_LABELS[offer.remote]}</dd>
            <dt className="text-slate-500">Salaire</dt><dd>{formatSalary(offer)}</dd>
            <dt className="text-slate-500">Trajet</dt><dd>{offer.commute_minutes == null ? "Non calculé" : `${formatCommute(offer.commute_minutes)} en transports depuis Levallois-Perret`}</dd>
            <dt className="text-slate-500">Famille</dt><dd>{offer.title_family ?? "—"}</dd>
            <dt className="text-slate-500">Source</dt><dd>{offer.sources.map(sourceLabel).join(", ")}</dd>
            <dt className="text-slate-500">Ajoutée le</dt><dd>{formatDate(offer.collected_at)}</dd>
            <dt className="text-slate-500">Statut</dt><dd>{STATUS_LABELS[offer.status]}</dd>
            <dt className="text-slate-500">Tri automatique</dt>
            <dd className={offer.prefilter === "rejetee" ? "text-red-700" : ""}>
              {offer.prefilter === "rejetee" ? "Écartée" : offer.prefilter === "retenue" ? "Retenue" : "En attente"}
              {offer.prefilter_reasons.length > 0 && ` — ${offer.prefilter_reasons.join(" · ")}`}
            </dd>
          </dl>
          <div className="mt-3 flex gap-3">
            {offer.original_url && (
              <a className="rounded bg-blue-700 px-3 py-1 text-sm text-white" href={offer.original_url} target="_blank" rel="noopener noreferrer">Voir l'annonce d'origine</a>
            )}
            <button className="rounded border px-3 py-1 text-sm" onClick={toggleArchive}>
              {offer.status === "archivee" ? "Réactiver" : "Archiver"}
            </button>
          </div>
          {offer.duplicates.length > 0 && (
            <div className="mt-6 rounded border border-amber-300 bg-amber-50 p-3 text-sm">
              <h3 className="font-semibold">Probablement la même offre, publiée ailleurs</h3>
              <ul className="mt-2 space-y-1">
                {offer.duplicates.map((d) => (
                  <li key={d.id} className="flex items-center gap-3">
                    <button className="text-blue-800 underline" onClick={() => onOpen(d.id)}>{d.title_raw}</button>
                    <span className="text-slate-600">{d.company_raw ?? "—"} · {d.city ?? "—"} · {d.sources.map(sourceLabel).join(", ")}</span>
                    <button className="ml-auto rounded border px-2 text-xs" onClick={() => split(d.id)} title="Ce n'est pas la même offre">Séparer</button>
                  </li>
                ))}
              </ul>
            </div>
          )}
          <h3 className="mt-6 font-semibold">Description</h3>
          <div className="mt-2 whitespace-pre-wrap text-sm leading-relaxed">{offer.description}</div>
        </article>
      )}
    </section>
  );
}
