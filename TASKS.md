# JobHunter — Suivi des tâches

Dernière mise à jour : 2026-12-14 · Phase en cours : **4 terminée** (test réel PRIM en attente de clé) → Phase 5 à présenter

## Phase 0 — Cadrage — Terminé
## Phase 1 — Architecture — Terminé (validée le 2026-12-14, D-05→D-09 validées)
Reste ouvert : test réel `claude -p` — **Bloqué** (CLI non installé), requis avant Phase 6.

## Phase 2 — Socle — Terminé
| Tâche | Statut |
|---|---|
| `uv` + Python 3.12 installés (hôte) | Terminé |
| backend : FastAPI, config, db, `/api/health`, CLI squelette | Terminé |
| Alembic, migration `0001` (D-10) | Terminé |
| frontend : Vite + React + TS + Tailwind, page d'état | Terminé |
| Docker Compose (`deploy/`), Dockerfiles, `.env.example`, `.gitignore` | Terminé |
| `make check` (ruff, pytest, eslint, vitest, build) | Terminé |
| README d'installation, CHANGELOG, TESTS, D-10/D-11 | Terminé |

Fichiers créés : `README.md`, `CHANGELOG.md`, `Makefile`, `.env.example`, `.gitignore`, `.dockerignore`, `deploy/docker-compose.yml`, `backend/**` (pyproject, uv.lock, Dockerfile, jobhunter/{api,core,cli}, alembic/, tests/), `frontend/**` (package.json, Dockerfile, configs, src/).

## Phase 3a — Ajout manuel et consultation — Terminé
| Tâche | Statut |
|---|---|
| Modèles SQLAlchemy des offres | Terminé |
| Normalisation (`pipeline/normalize.py`) | Terminé |
| API offres (création manuelle, liste, détail, statut) | Terminé |
| Interface : liste, fiche, formulaire | Terminé |
| Tests unitaires, intégration, front, recette navigateur | Terminé |

Fichiers créés : `backend/jobhunter/{models/__init__.py, pipeline/normalize.py, pipeline/manual.py, schemas/offers.py, api/offers.py, core/deps.py}`, `backend/tests/{conftest.py, test_normalize.py, test_offers_api.py}`, `frontend/src/{api.ts, OfferList.tsx, OfferView.tsx, OfferForm.tsx, offers.test.tsx}`. Modifiés : `api/main.py`, `App.tsx`, `App.test.tsx`, `Makefile`, `pyproject.toml`.

## Phase 3b — France Travail et dédoublonnage — Terminé (accès API en attente)
| Tâche | Statut |
|---|---|
| Connecteur France Travail (OAuth2, pagination, reprise, incrémental) | Terminé |
| Ingestion commune + dédoublonnage exact et approché | Terminé |
| `jobhunter collect` / `make collect`, historique des collectes | Terminé |
| API et UI : groupes de doublons (séparer/fusionner), page Collectes | Terminé (fusion : API seulement) |
| Tests (56 back, 7 front) + recette navigateur sur données fictives | Terminé |
| Collecte réelle France Travail | **En attente** — identifiants valides, mais l'API Offres d'emploi est désormais « accessible sous conditions » : demande à déposer par l'utilisateur (brouillon fourni le 2026-12-14). Repli : alertes email (Phase 10) |

Fichiers créés : `backend/jobhunter/{connectors/base.py, connectors/france_travail.py, pipeline/ingest.py, pipeline/collect.py, pipeline/groups.py, api/runs.py}`, `backend/tests/{test_france_travail.py, test_ingest_collect.py, fixtures/france_travail_search.json}`, `frontend/src/Runs.tsx`. Modifiés : `cli.py`, `config.py`, `models`, `normalize.py`, `manual.py`, `api/offers.py`, `schemas/offers.py`, front (api, liste, fiche, App), `Makefile`, `.env.example`.

## Phase 4a — Sites carrière et tri — Terminé
| Tâche | Statut |
|---|---|
| Connecteurs Greenhouse, Lever, Ashby ; Welcome Kit écarté (D-14) | Terminé |
| Référentiel communes IDF + reconnaissance des lieux | Terminé |
| Entreprises suivies : liste de départ, découverte, ajout manuel (migration 0002) | Terminé |
| Pré-filtrage déterministe avec motifs (D-15) | Terminé |
| Collecte toutes sources, expiration, CLI | Terminé |
| Interface : tri retenues/écartées, page Entreprises suivies | Terminé |
| Tests (94 back, 8 front), collecte réelle, recette | Terminé |

Résultat réel : 59 boards suivis, 711 offres IDF, **69 retenues**.
Cas limites à arbitrer par l'utilisateur (écartés par défaut, D-15) : AI/GenAI engineer, ML engineer, data engineer, DevOps/SRE/infrastructure, engineering manager, security engineer.

Fichiers créés : `backend/jobhunter/{connectors/ats.py, pipeline/geo.py, pipeline/prefilter.py, pipeline/discovery.py, api/companies.py, data/communes_idf.json, data/ats_seed.txt}`, `backend/alembic/versions/0002_ats_tracking.py`, `backend/tests/{test_geo.py, test_ats.py, fixtures/ats.py}`, `frontend/src/Companies.tsx`. Modifiés : ingest, collect, cli, models, normalize, api/offers, schemas, front (api, liste, fiche, App, tests), Makefile.

## Phase 4b — Temps de trajet — Terminé (test réel en attente)
| Tâche | Statut |
|---|---|
| Centres communes IDF + arrondissements de Paris | Terminé |
| Calcul PRIM/Navitia, cache, budget, quota (`pipeline/commute.py`) | Terminé |
| Règle de tri 1 h 30, motif ; intégration `make collect` | Terminé |
| Interface : colonne, tri, fiche, page Collectes | Terminé |
| Tests (99 back, 8 front) | Terminé |
| Calcul réel | **En attente** — `PRIM_API_KEY` vide dans `.env` |

Fichiers créés : `backend/jobhunter/pipeline/commute.py`, `backend/jobhunter/data/paris_arrondissements.json`, `backend/tests/test_commute.py`. Modifiés : geo, prefilter, cli, config, api/offers, schemas, données communes (centres), front (api, liste, fiche, Collectes, tests), `.env.example`.

## Décisions récentes
- 2026-12-14 — D-14 (proposée) : ATS Greenhouse/Lever/Ashby, Welcome Kit écarté, hors IDF non stocké.
- 2026-12-14 — D-15 (proposée) : règles de pré-filtrage.
- 2026-12-14 — D-13 (proposée) : recherche France Travail par ROME M1805 ; doublons approchés pg_trgm + Jaccard.
- 2026-12-14 — D-12 : candidature automatisée avec validation groupée ; Phase 12 prévue après la 9 (cahier v0.4).

## Problèmes connus
- Node hôte 20.11 incompatible Vite 8 → contourné par Docker (D-11).
- Avertissement pytest (dépréciation dans une dépendance), sans impact.
- Front Docker : le code est copié à la construction → `make up` après chaque modification (pas de rechargement à chaud). À améliorer si gênant.
- Dédoublonnage approché, fusion/scission : Phase 3b.
- `ARCHITECTURE.md` mentionne `docs/` pour la doc ; elle reste à la racine (lisibilité) — à harmoniser.

## Prochaines actions
1. Utilisateur : clé PRIM dans `.env` (`PRIM_API_KEY`) puis `make collect` → vérifier les temps calculés sur quelques offres.
2. Utilisateur : arbitrer les cas limites du tri (D-15) ; valider D-13 à D-15.
3. Présenter la Phase 5 (profil candidat, suivi des candidatures, tableau de bord).
4. Utilisateur : demande d'accès API Offres d'emploi France Travail.
5. Avant Phase 6 : installer Claude Code CLI et se connecter.
