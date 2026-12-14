# JobHunter — Suivi des tâches

Dernière mise à jour : 2026-12-14 · Phase en cours : **2 — Socle** (Terminé, en attente de validation)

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

## Problèmes connus
- Node hôte 20.11 incompatible Vite 8 → contourné par Docker (D-11).
- Avertissement pytest (dépréciation dans une dépendance), sans impact.
- `ARCHITECTURE.md` mentionne `docs/` pour la doc ; elle reste à la racine (lisibilité) — à harmoniser.

## Prochaines actions
1. Utilisateur : valider la Phase 2.
2. Utilisateur : créer le dépôt GitHub privé `jobhunter` → `git init` + premier commit.
3. Utilisateur : obtenir les identifiants API France Travail (francetravail.io) pour la Phase 3.
4. Présentation de la Phase 3 (France Travail, ajout manuel, dédup, liste/détail).
5. Avant Phase 6 : installer Claude Code CLI et se connecter.
