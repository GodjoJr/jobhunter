# Changelog

## 0.5.0 — 2026-12-14 — Phase 4b (temps de trajet)
- Calcul du temps de trajet en transports depuis Levallois-Perret (API PRIM / Navitia, départ mardi 8 h 30), un appel par commune ou arrondissement de Paris, mis en cache (`commute_cache`) ; budget d'appels par exécution, arrêt propre sur quota.
- Tri : offres à plus d'1 h 30 écartées (« trajet 1 h 40 (> 1 h 30) ») ; commune non précisée → « trajet inconnu ».
- `jobhunter commute` ; intégré à `make collect`. Colonne et tri « Trajet » dans l'interface ; étape visible dans Collectes.
- Référentiel : centres des communes IDF et des 20 arrondissements de Paris.

## 0.4.0 — 2026-12-14 — Phase 4a (sites carrière, tri automatique)
- Connecteurs Greenhouse, Lever, Ashby (API publiques) ; offres hors Île-de-France ignorées à la collecte ; offres retirées d'un board → « expirée ».
- Référentiel des 1 266 communes d'Île-de-France (geo.api.gouv.fr) : reconnaissance des lieux (« Dublin; Paris, France », « La Défense », codes postaux).
- Entreprises suivies : liste de départ (149 noms), découverte depuis les offres, ajout manuel ; sondages mémorisés 90 j (migration `0002`).
- Pré-filtrage déterministe (CDI, intitulés de développement, IDF) avec motifs ; offres écartées consultables.
- `jobhunter collect [all|…]`, `jobhunter discover`, `jobhunter prefilter` ; `make collect` = toutes les sources actives (France Travail désactivée en attendant l'accès).
- Interface : filtre Retenues/Écartées, motifs, page « Entreprises suivies » (ajout, suivi on/off).
- Correctif : une offre fusionnée n'est mise à jour que par sa source d'origine (plus d'aller-retour entre sources).

## 0.3.0 — 2026-12-14 — Phase 3b (France Travail, dédoublonnage)
- Connecteur API France Travail « Offres d'emploi v2 » : OAuth2, CDI, Île-de-France (lots de 5 départements), métier ROME M1805, pagination `range`, collecte incrémentale (`publieeDepuis`), reprise sur 401/429/5xx, recherche tronquée signalée.
- Ingestion commune à toutes les sources (`pipeline/ingest.py`) : mise à jour historisée, doublon exact (empreinte, URL canonique) rattaché, doublon approché (entreprise + département + titres pg_trgm + ±14 j, confirmé par similarité des descriptions) regroupé.
- Commande `jobhunter collect france-travail [--full]` / `make collect` ; historique dans `pipeline_run`, erreurs dans `collection_error`.
- API : `POST /api/dedup-groups/{id}/split`, `POST /api/dedup-groups/merge`, `GET /api/runs` ; la liste n'affiche que l'offre maîtresse de chaque groupe.
- Interface : badge « +N doublon(s) », colonne Source, bloc « publiée ailleurs » avec bouton Séparer, page Collectes.

## 0.2.0 — 2026-12-14 — Phase 3a (Ajout manuel et consultation)
- Modèles SQLAlchemy : `source`, `dedup_group`, `job_offer`, `job_offer_source`, `job_offer_history`.
- Normalisation (`pipeline/normalize.py`) : titre, famille de poste, entreprise, lieu (ville, CP, département dont Corse/DOM), contrat, télétravail, salaire, nettoyage HTML, URL canonique, empreinte de contenu.
- API : `POST /api/offers/manual` (409 si doublon exact : même contenu ou même URL canonique), `GET /api/offers` (recherche, filtres statut/contrat/télétravail/département, tri, pagination), `GET /api/offers/{id}`, `PATCH /api/offers/{id}` (statut, historisé).
- Interface : liste filtrable, fiche détail (archiver/réactiver), formulaire d'ajout avec détection automatique.
- Tests d'intégration sur base dédiée `jobhunter_test` ; `make check` démarre PostgreSQL si besoin.

## 0.1.0 — 2026-12-14 — Phase 2 (Socle)
- Monorepo : `backend/` (FastAPI, SQLAlchemy 2, Alembic, pydantic-settings), `frontend/` (Vite 8, React, TS, Tailwind 4), `deploy/`, `ai-sandbox/`, `data/`.
- Docker Compose : PostgreSQL 16, API (migrations au démarrage), front avec proxy `/api`.
- Route `GET /api/health` (200 / 503 selon la base) ; page d'accueil affichant l'état.
- Migration Alembic `0001` = `db/schema.sql` ; table de version dans le schéma `alembic`.
- `make check` : ruff, pytest, eslint, vitest, build.
- README d'installation, `.env.example`, `.gitignore`.
