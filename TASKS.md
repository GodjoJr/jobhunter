# JobHunter — Suivi des tâches

Dernière mise à jour : 2026-12-14 · Phase en cours : **3b — France Travail et dédoublonnage** (À faire, en attente de validation)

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

## Décisions récentes
- 2026-12-14 — D-12 : candidature automatisée avec validation groupée ; Phase 12 prévue après la 9 (cahier v0.4).

## Problèmes connus
- Node hôte 20.11 incompatible Vite 8 → contourné par Docker (D-11).
- Avertissement pytest (dépréciation dans une dépendance), sans impact.
- Front Docker : le code est copié à la construction → `make up` après chaque modification (pas de rechargement à chaud). À améliorer si gênant.
- Dédoublonnage approché, fusion/scission : Phase 3b.
- `ARCHITECTURE.md` mentionne `docs/` pour la doc ; elle reste à la racine (lisibilité) — à harmoniser.

## Prochaines actions
1. Utilisateur : tester l'application (README) et faire ses retours.
2. Utilisateur : créer un compte francetravail.io et une application avec l'API « Offres d'emploi v2 » → identifiants dans `.env`.
3. Valider la Phase 3b → développement.
4. Avant Phase 6 : installer Claude Code CLI et se connecter.
