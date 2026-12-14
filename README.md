# JobHunter

Outil personnel d'agrégation d'offres d'emploi tech (mono-utilisateur, ce Mac). Voir `CAHIER_DES_CHARGES.md`, `ARCHITECTURE.md`, `ROADMAP.md`.

## Prérequis
- Docker Desktop
- `uv` (`curl -LsSf https://astral.sh/uv/install.sh | sh`) — installe Python 3.12 pour le projet (D-08)
- Claude Code CLI connecté à l'abonnement (à partir de la Phase 6 seulement)

Node n'est pas requis sur l'hôte : le front tourne et se teste dans un conteneur `node:22` (D-11).

## Installation
```bash
cp .env.example .env && chmod 600 .env
make up
```
- Front : http://127.0.0.1:5173
- API : http://127.0.0.1:8000/api/health (docs : `/docs`)
- PostgreSQL : `127.0.0.1:5433` (utilisateur/base `jobhunter`)

Tous les ports sont liés à `127.0.0.1` uniquement. Les migrations s'appliquent au démarrage de l'API.

## Commandes
| Commande | Effet |
|---|---|
| `make up` / `make down` / `make logs` | Démarrer / arrêter / suivre la stack |
| `make migrate` | Appliquer les migrations depuis l'hôte |
| `make check` | Lint + tests back (ruff, pytest) et front (eslint, vitest, build) |
| `docker compose -f deploy/docker-compose.yml down -v` | Arrêt **avec suppression des données** |
