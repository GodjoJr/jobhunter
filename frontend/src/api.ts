export type Contract = "cdi" | "cdd" | "freelance" | "alternance" | "stage" | "interim" | "autre" | "inconnu";
export type Remote = "sur_site" | "hybride" | "full_remote" | "inconnu";
export type Status = "active" | "expiree" | "archivee";

export type OfferSummary = {
  id: string;
  title_raw: string;
  title_family: string | null;
  company_raw: string | null;
  city: string | null;
  department: string | null;
  remote: Remote;
  contract: Contract;
  salary_min: number | null;
  salary_max: number | null;
  salary_period: string | null;
  published_at: string | null;
  collected_at: string;
  status: Status;
  sources: string[];
};

export type OfferDetail = OfferSummary & {
  description: string;
  location_raw: string | null;
  postcode: string | null;
  original_url: string | null;
  apply_url: string | null;
  updated_at: string;
};

export type OfferPage = { items: OfferSummary[]; total: number; page: number; page_size: number };

export type ManualOffer = {
  title: string;
  company?: string;
  description: string;
  location?: string;
  url?: string;
  contract?: Contract;
  remote?: Remote;
  salary?: string;
};

export class ApiError extends Error {
  constructor(public status: number, message: string, public data?: unknown) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, { headers: { "Content-Type": "application/json" }, ...init });
  const body = await r.json().catch(() => null);
  if (!r.ok) {
    const detail = body?.detail;
    const msg =
      typeof detail === "string"
        ? detail
        : Array.isArray(detail)
          ? detail.map((d: { loc: string[]; msg: string }) => `${d.loc.at(-1)} : ${d.msg}`).join(" · ")
          : (detail?.message ?? `Erreur ${r.status}`);
    throw new ApiError(r.status, msg, detail);
  }
  return body as T;
}

export const api = {
  list: (params: Record<string, string>) =>
    request<OfferPage>(`/api/offers?${new URLSearchParams(params)}`),
  get: (id: string) => request<OfferDetail>(`/api/offers/${id}`),
  create: (data: ManualOffer) =>
    request<OfferDetail>("/api/offers/manual", { method: "POST", body: JSON.stringify(data) }),
  setStatus: (id: string, status: Status) =>
    request<OfferDetail>(`/api/offers/${id}`, { method: "PATCH", body: JSON.stringify({ status }) }),
};

export const CONTRACT_LABELS: Record<Contract, string> = {
  cdi: "CDI", cdd: "CDD", freelance: "Freelance", alternance: "Alternance",
  stage: "Stage", interim: "Intérim", autre: "Autre", inconnu: "Non précisé",
};
export const REMOTE_LABELS: Record<Remote, string> = {
  sur_site: "Sur site", hybride: "Hybride", full_remote: "Full remote", inconnu: "Non précisé",
};
export const STATUS_LABELS: Record<Status, string> = {
  active: "Active", expiree: "Expirée", archivee: "Archivée",
};

export function formatSalary(o: Pick<OfferSummary, "salary_min" | "salary_max" | "salary_period">) {
  if (o.salary_min == null) return "—";
  const f = (n: number) => (n >= 1000 ? `${Math.round(n / 1000)} k€` : `${n} €`);
  const range = o.salary_min === o.salary_max ? f(o.salary_min) : `${f(o.salary_min)} – ${f(o.salary_max!)}`;
  const unit = { annuel: "/an", mensuel: "/mois", journalier: "/jour", horaire: "/h" }[o.salary_period ?? ""] ?? "";
  return range + unit;
}

export const formatDate = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString("fr-FR") : "—");
