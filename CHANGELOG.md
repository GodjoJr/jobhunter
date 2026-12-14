# Changelog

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
