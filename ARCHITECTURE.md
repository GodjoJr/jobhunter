# JobHunter — Architecture (Phase 1, v1)

Statut : **En attente** (validation utilisateur) — 2026-12-03

## 1. Vue d'ensemble

```
                    ┌──────────────────────── Mac (hôte) ────────────────────────┐
  launchd (1–2×/j) ─┤                                                            │
  ou bouton UI  ────┼─► jobhunter run  (CLI Python, venv uv)                     │
                    │      │  collect → normalize → dedup → prefilter            │
                    │      │  → triage (Claude) → analysis (Claude)              │
                    │      │                                                     │
                    │      ├──► claude -p … (binaire Claude Code, connexion      │
                    │      │     abonnement dans le trousseau macOS)             │
                    │      │                                                     │
                    │      ▼                                                     │
                    │   ┌──────── Docker ────────┐                               │
  Navigateur ◄──────┼── │ frontend (Vite/nginx)  │                               │
  127.0.0.1:5173    │   │ api (FastAPI)          │──► PostgreSQL 16 (volume)     │
                    │   └────────────────────────┘                               │
                    └────────────────────────────────────────────────────────────┘
```

- **PostgreSQL**, **API** et **frontend** : Docker Compose, ports liés à `127.0.0.1`.
- **Pipeline + appels Claude** : process Python **sur l'hôte** (D-03), lancé à la demande puis terminé. Pas de démon.
- Le bouton « Lancer » du backoffice ne peut pas exécuter `claude` depuis le conteneur : l'API **crée une demande d'exécution** (`pipeline_run` en état `requested`) et un **agent launchd « déclencheur »** sur l'hôte la prend en charge (voir §4). Concrètement, l'API écrit un fichier dans un volume partagé surveillé par launchd (`WatchPaths`) → démarrage quasi immédiat, sans démon.

## 2. Arborescence du dépôt (monorepo, D-04)

```
jobhunter/
├─ backend/            FastAPI, SQLAlchemy, Alembic, logique métier partagée
│  └─ jobhunter/
│     ├─ api/          routes REST
│     ├─ core/         config, db, logging, sécurité
│     ├─ models/       SQLAlchemy
│     ├─ schemas/      Pydantic (dont contrats IA générés depuis contracts/)
│     ├─ connectors/   un module par source (interface §5)
│     ├─ pipeline/     normalize, dedup, prefilter, commute
│     ├─ ai/           runner claude -p, file d'attente, prompts, validation
│     └─ cli.py        `jobhunter run|schedule|db`
├─ frontend/           Vite + React + TS + Tailwind
├─ contracts/          JSON Schemas IA + exemples
├─ prompts/            gabarits de prompts versionnés
├─ ai-sandbox/         répertoire de travail vide de claude -p (O1)
├─ db/                 schema.sql de référence
├─ deploy/             docker-compose.yml, plist launchd
├─ data/               (gitignoré) CV, sauvegardes
└─ docs/               CAHIER_DES_CHARGES, ARCHITECTURE, DECISIONS, ROADMAP, TASKS, TESTS, SOURCES, CHANGELOG
```

Le CLI hôte et l'API partagent le même paquet Python `backend/jobhunter` (aucune duplication).

## 3. Pipeline

| Étape | Entrée → sortie | Idempotence | Claude |
|---|---|---|---|
| collect | connecteurs → `job_offer_source.raw_payload` | upsert sur `(source_id, source_offer_id)` | non |
| normalize | brut → `job_offer` (titre, ville, contrat, salaire, `description_core`, `content_hash`) | recalcul si hash change, diff → `job_offer_history` | non |
| dedup | `job_offer` → `dedup_group` | exact puis trigram + simhash ; groupes manuels jamais modifiés | non |
| prefilter | règles §12.2 du CDC + trajet (F14) → `prefilter` | pur, rejouable | non |
| triage | offres `retenue` sans triage valide → `offer_triage` | `cache_key` | oui (léger) |
| analysis | offres `go=true` → `offer_analysis` | `cache_key` | oui |
| application | à la demande depuis l'UI → `application_document` | — | oui (modèle fort) |

`cache_key = sha256(kind | content_hash | profile_hash | prompt_version | model)`.

### File d'attente (D-02)
- `ai_task` ; prise de lot : `SELECT … WHERE state IN ('pending','deferred') AND (not_before IS NULL OR not_before < now()) ORDER BY priority DESC, created_at LIMIT :k FOR UPDATE SKIP LOCKED`, puis `state='running', locked_until=now()+15 min`.
- Reprise : au démarrage, les tâches `running` dont `locked_until < now()` repassent `pending`.
- Quota atteint : la tâche passe `deferred`, `not_before` = heure de réinitialisation si connue sinon +1 h ; le run se termine en `quota_reached` ; les étapes non IA sont déjà persistées.
- Verrou global : `pg_try_advisory_lock(42)` → une seule exécution du pipeline à la fois.

## 4. Lancement & planification
- `jobhunter run [--steps …] [--trigger manuel|planifie]` : point d'entrée unique.
- `jobhunter schedule install` : lit la table `schedule`, génère `~/Library/LaunchAgents/fr.jobhunter.run.plist` (`StartCalendarInterval`), `launchctl bootstrap`. launchd rattrape une exécution manquée pendant la veille.
- Agent déclencheur `fr.jobhunter.trigger.plist` : `WatchPaths` sur `data/run-requests/` ; l'API y dépose un fichier lorsqu'on clique « Lancer » ; l'agent exécute `jobhunter run --request <id>`.
- Avant le pipeline : `docker compose up -d db` si la base ne répond pas.

## 5. Interface des connecteurs
```python
class Connector(Protocol):
    id: str                                   # = source.id
    def fetch(self, since: datetime | None, criteria: SearchCriteria) -> Iterator[RawOffer]: ...

@dataclass
class RawOffer:
    source_offer_id: str
    url: str | None
    payload: dict                             # brut, stocké tel quel
    def to_normalized(self) -> NormalizedOfferIn: ...   # mapping propre à la source
```
- Chaque connecteur : rate limit, timeout, retry exponentiel (httpx), erreurs → `collection_error` sans interrompre les autres sources.
- Tests : fixtures de réponses réelles anonymisées, aucun appel réseau en CI.

## 6. Intégration Claude Code (D-05, D-06)
Commande type (passes triage/analysis) :
```
cd ai-sandbox && claude -p \
  --model <modèle configuré> \
  --system-prompt-file ../prompts/analysis.system.md \
  --tools "" --max-turns 1 \
  --strict-mcp-config --setting-sources project \
  --disable-slash-commands --no-session-persistence \
  --output-format json --json-schema "$(cat ../contracts/analysis.schema.json)"
# données (profil résumé + offres) sur stdin
```
- `--system-prompt` **remplace** le prompt système de Claude Code (plusieurs milliers de tokens) par notre prompt court : principal levier O1.
- `--bare` **interdit** : il ignore la connexion abonnement et exige `ANTHROPIC_API_KEY`.
- Lancement via `subprocess.run(..., env=env_filtré, timeout=…)`. `env_filtré` retire `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN`, `ANTHROPIC_BASE_URL`, `CLAUDE_CODE_USE_*` ; le runner refuse de démarrer si l'une est définie dans `.env`.
- Sortie : enveloppe JSON du CLI → champ `structured_output` (absent = échec) validé à nouveau par Pydantic + jsonschema ; usage tokens enregistré dans `ai_call`.
- Erreurs : code ≠ 0 ou `is_error` → classement `quota` (motif « usage limit » / « rate limit »), `timeout`, `error` ; lot invalide → relance des seules offres en échec (O7).
- Identifiants courts `o1…o10` dans le lot ; correspondance avec les UUID conservée en Python.
- Version du CLI épinglée dans la doc ; test de fumée `jobhunter ai check` (1 appel minimal) avant chaque run planifié.

## 7. API REST (préfixe `/api`)
| Ressource | Routes |
|---|---|
| Offres | `GET /offers` (filtres, tri, pagination) · `GET /offers/{id}` · `POST /offers/manual` · `PATCH /offers/{id}` (statut) |
| Doublons | `GET /dedup-groups/{id}` · `POST /dedup-groups/{id}/split` · `POST /dedup-groups/merge` |
| Analyse | `POST /offers/{id}/reanalyze` · `GET /ai/queue` · `GET /ai/calls` |
| Profil | `GET/PUT /profile` · `GET /profile/history` · `GET/POST/DELETE /cvs` |
| Critères | `GET/PUT /criteria` |
| Candidatures | `GET/POST /applications` · `PATCH /applications/{id}` · `POST /applications/{id}/events` · `POST /applications/{id}/generate` · `GET/PUT /applications/{id}/documents/{docId}` |
| Sources | `GET /sources` · `PATCH /sources/{id}` · `GET/PATCH /ats-companies` |
| Exécutions | `POST /runs` (demande) · `GET /runs` · `GET /runs/{id}` |
| Planification | `GET/PUT /schedules` (puis `jobhunter schedule install` côté hôte via le déclencheur) |
| Stats | `GET /stats/dashboard` · `GET /stats/funnel` |

Validation Pydantic sur toutes les entrées ; SQLAlchemy paramétré uniquement ; pas d'authentification (liaison `127.0.0.1`).

## 8. Sécurité
- Secrets (clés France Travail, IDFM, IMAP) : `.env` hors dépôt, permissions 600. Pas de stockage en base au MVP.
- Contenu des offres = donnée non fiable : délimité dans les prompts, Claude sans outils, sortie validée par schéma, `inj` remonté dans l'UI.
- Données envoyées à Claude : profil résumé (sans coordonnées) + `description_core`.
- Sauvegarde : `pg_dump` en fin de run planifié, rotation 14 jours dans `data/backups/`.

## 9. Schéma de données
Voir `db/schema.sql` (21 tables). Relations principales :
```
source ─< job_offer_source >─ job_offer >─ dedup_group ─< application ─< application_event
                                  │                               └─< application_document
                                  ├─ offer_triage, offer_analysis (1-1, cache_key)
                                  └─< ai_task ;  ai_call ─< offer_* / application_document
candidate_profile (1) ─< candidate_profile_history ; cv_version ; search_criteria (1) ; schedule ; commute_cache
```
