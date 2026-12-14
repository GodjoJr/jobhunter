import { useState, type FormEvent } from "react";
import { api, ApiError, CONTRACT_LABELS, REMOTE_LABELS, type ManualOffer } from "./api";

const field = "w-full rounded border border-slate-300 px-2 py-1";

export default function OfferForm({ onCreated, onCancel }: { onCreated: (id: string) => void; onCancel: () => void }) {
  const [error, setError] = useState<string | null>(null);
  const [duplicateId, setDuplicateId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const fd = new FormData(e.currentTarget);
    const data: Record<string, string> = {};
    fd.forEach((v, k) => { if (String(v).trim()) data[k] = String(v).trim(); });
    setBusy(true); setError(null); setDuplicateId(null);
    try {
      const offer = await api.create(data as unknown as ManualOffer);
      onCreated(offer.id);
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setDuplicateId((err.data as { offer_id: string }).offer_id);
        setError("Cette offre est déjà enregistrée.");
      } else setError(err instanceof Error ? err.message : String(err));
    } finally { setBusy(false); }
  }

  return (
    <form onSubmit={submit} className="max-w-2xl space-y-3 rounded border bg-white p-4">
      <h2 className="text-lg font-semibold">Ajouter une offre</h2>
      <p className="text-sm text-slate-600">Copiez-collez l'annonce. Contrat, télétravail, lieu et salaire sont détectés si vous laissez les champs vides.</p>
      <label className="block text-sm">Intitulé du poste *<input name="title" required minLength={2} className={field} /></label>
      <label className="block text-sm">Entreprise<input name="company" className={field} /></label>
      <label className="block text-sm">Lieu (ex. « Paris 75011 »)<input name="location" className={field} /></label>
      <label className="block text-sm">Lien de l'annonce<input name="url" type="url" className={field} /></label>
      <div className="flex gap-3">
        <label className="block flex-1 text-sm">Contrat
          <select name="contract" className={field} defaultValue="">
            <option value="">Détecter</option>
            {Object.entries(CONTRACT_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
        </label>
        <label className="block flex-1 text-sm">Télétravail
          <select name="remote" className={field} defaultValue="">
            <option value="">Détecter</option>
            {Object.entries(REMOTE_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
        </label>
        <label className="block flex-1 text-sm">Salaire (ex. « 45-55k€ »)<input name="salary" className={field} /></label>
      </div>
      <label className="block text-sm">Description * (20 caractères min.)<textarea name="description" required minLength={20} rows={12} className={field} /></label>
      {error && (
        <p className="text-sm text-red-700">
          {error}{" "}
          {duplicateId && <button type="button" className="underline" onClick={() => onCreated(duplicateId)}>Voir l'offre existante</button>}
        </p>
      )}
      <div className="flex gap-2">
        <button disabled={busy} className="rounded bg-blue-700 px-3 py-1 text-white disabled:opacity-50">{busy ? "Enregistrement…" : "Enregistrer"}</button>
        <button type="button" className="rounded border px-3 py-1" onClick={onCancel}>Annuler</button>
      </div>
    </form>
  );
}
