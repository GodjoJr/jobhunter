# Changelog

## 0.1.0 — 2026-12-14 — Phase 2 (Socle)
- Monorepo : `backend/` (FastAPI, SQLAlchemy 2, Alembic, pydantic-settings), `frontend/` (Vite 8, React, TS, Tailwind 4), `deploy/`, `ai-sandbox/`, `data/`.
- Docker Compose : PostgreSQL 16, API (migrations au démarrage), front avec proxy `/api`.
- Route `GET /api/health` (200 / 503 selon la base) ; page d'accueil affichant l'état.
- Migration Alembic `0001` = `db/schema.sql` ; table de version dans le schéma `alembic`.
- `make check` : ruff, pytest, eslint, vitest, build.
- README d'installation, `.env.example`, `.gitignore`.
