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
  prefilter: "en_attente" | "retenue" | "rejetee";
  prefilter_reasons: string[];
  commute_minutes: number | null;
  sources: string[];
  duplicate_count: number;
};

export type DuplicateRef = { id: string; title_raw: string; company_raw: string | null; city: string | null; sources: string[]; is_master: boolean };

export type Run = { id: string; trigger: string; steps: string[]; state: string; started_at: string; finished_at: string | null; stats: Record<string, number>; error: string | null; errors: string[] };

export type AtsCompany = { id: string; company_name: string | null; company_normalized: string; ats: string; board_slug: string; enabled: boolean; origin: string; discovered_at: string; last_checked_at: string | null; offers: number };

export type OfferDetail = OfferSummary & {
  description: string;
  location_raw: string | null;
  postcode: string | null;
  original_url: string | null;
  apply_url: string | null;
  updated_at: string;
  dedup_group_id: string | null;
  duplicates: DuplicateRef[];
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
  split: (groupId: string, offerId: string) =>
    fetch(`/api/dedup-groups/${groupId}/split`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ offer_id: offerId }) })
      .then((r) => { if (!r.ok) throw new ApiError(r.status, `Erreur ${r.status}`); }),
  runs: () => request<Run[]>("/api/runs"),
  companies: () => request<AtsCompany[]>("/api/ats-companies"),
  addCompany: (name: string) =>
    request<AtsCompany[]>("/api/ats-companies", { method: "POST", body: JSON.stringify({ name }) }),
  setCompanyEnabled: (id: string, enabled: boolean) =>
    request<AtsCompany>(`/api/ats-companies/${id}`, { method: "PATCH", body: JSON.stringify({ enabled }) }),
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
export const SOURCE_LABELS: Record<string, string> = {
  manuel: "Ajout manuel", france_travail: "France Travail", ats_greenhouse: "Greenhouse",
  ats_lever: "Lever", ats_ashby: "Ashby", ats_welcomekit: "Welcome Kit",
  greenhouse: "Greenhouse", lever: "Lever", ashby: "Ashby",
};
export const sourceLabel = (s: string) => SOURCE_LABELS[s] ?? s;

export const STATUS_LABELS: Record<Status, string> = {
  active: "Active", expiree: "Expirée", archivee: "Archivée",
};

export function formatSalary(o: Pick<OfferSummary, "salary_min" | "salary_max" | "salary_period">) {
  if (o.salary_min == null) return "—";
  const f = (n: number) => (n >= 1000 ? `${(n / 1000).toLocaleString("fr-FR", { maximumFractionDigits: 1 })} k€` : `${n} €`);
  const range = o.salary_min === o.salary_max ? f(o.salary_min) : `${f(o.salary_min)} – ${f(o.salary_max!)}`;
  const unit = { annuel: "/an", mensuel: "/mois", journalier: "/jour", horaire: "/h" }[o.salary_period ?? ""] ?? "";
  return range + unit;
}

export const formatDate = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString("fr-FR") : "—");

export const formatCommute = (m: number | null) =>
  m == null ? "—" : m >= 60 ? `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, "0")}` : `${m} min`;
