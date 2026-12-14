# JobHunter — Tests

## Phase 1 — 2026-12-03
| Test | Méthode | Résultat |
|---|---|---|
| `db/schema.sql` s'applique | PostgreSQL 16-alpine jetable, `psql -v ON_ERROR_STOP=1` | OK — 21 tables, 6 sources initiales |
| Schémas JSON valides (draft 2020-12) | `jsonschema.check_schema` | OK ×3 |
| Exemples valides acceptés | `contracts/examples/*.valid.json` | OK ×3 |
| Exemples invalides rejetés | `contracts/examples/*.invalid.json` | OK ×3 (3–4 erreurs chacun) |
| Appel réel `claude -p` | — | **Non réalisé** : CLI absent du Mac |

## Phase 2 — 2026-12-14
| Test | Méthode | Résultat |
|---|---|---|
| Lint back | `ruff check` + `ruff format --check` | OK |
| `/api/health` base OK / base KO | pytest (TestClient, `db_ok` simulé) | OK ×2 |
| Front : état OK / API injoignable | vitest + Testing Library | OK ×2 |
| Lint + build front | eslint, `tsc -b && vite build` (node:22) | OK |
| Stack démarre | `make up` sur volume vierge | OK — 3 conteneurs |
| Health réel + proxy front | `curl :8000/api/health`, `curl :5173/api/health` | OK — `database: true` |
| Migration initiale | 21 tables `public`, 6 sources, version `0001` | OK |
| Redémarrage API (migration idempotente) | `compose restart api` | OK |
| Base arrêtée | `compose stop db` → 503 `degraded`, puis retour 200 | OK |
| Cycle `downgrade base` → `upgrade head` | Alembic depuis l'hôte | OK |

## Phase 3a — 2026-12-14
| Test | Méthode | Résultat |
|---|---|---|
| Normalisation (titre, famille, entreprise, lieu ×7, contrat ×5, télétravail ×5, salaire ×6, URL, empreinte) | pytest unitaire | OK — 35 cas |
| Création + normalisation, valeurs explicites prioritaires | pytest + PostgreSQL `jobhunter_test` | OK |
| Doublon exact (contenu, URL canonique) → 409 avec id existant | idem | OK |
| Validation des entrées (titre vide, description courte, URL invalide, contrat inconnu) → 422 | idem | OK |
| Liste : filtres, recherche sans accents, pagination, tri salaire | idem | OK |
| Détail, 404, id invalide ; archivage historisé, statut invalide → 422 | idem | OK |
| Front : formatage salaire, liste + filtres, formulaire + doublon, archivage | vitest | OK — 6 tests |
| Recette manuelle navigateur (stack Docker) : ajout → fiche → archivage → liste vide ; doublon URL → 409 | navigateur | OK |

## Phase 3b — 2026-12-14
| Test | Méthode | Résultat |
|---|---|---|
| Mapping France Travail (lieu, salaire « sur 12 mois », partenaire, alternance, compétences) | pytest, fixture anonymisée | OK |
| Paramètres, pagination 206/Content-Range, 204, lots de départements, anti-doublon intra-collecte | pytest, `httpx.MockTransport` | OK |
| 401 → nouveau jeton, 429 → nouvel essai, authentification refusée, recherche tronquée | idem | OK |
| Ingestion : créée / inchangée / mise à jour historisée / doublon exact / groupé / non groupé (autre entreprise, autre description) | pytest + PostgreSQL | OK |
| Liste = offres maîtresses + nb de doublons ; scission ; fusion ; 404 | idem | OK |
| Collecte : stats, incrémentale, échec historisé, offre invalide → run partiel ; CLI sans identifiants | idem | OK |
| Front : badge doublons, séparation, salaire décimal | vitest | OK — 7 tests |
| Recette navigateur (données fictives, supprimées ensuite) : liste, badge, fiche, Séparer, page Collectes | navigateur | OK |
| **Collecte réelle France Travail** | `make collect` | **Bloqué** — `invalid_client` : identifiants de `.env` refusés |

## Phase 4a — 2026-12-14
| Test | Méthode | Résultat |
|---|---|---|
| Reconnaissance des lieux (20 cas : multi-lieux, alias, CP, hors IDF, télétravail) | pytest | OK |
| Mapping Greenhouse / Lever / Ashby (contrat, télétravail, salaire, lieu, HTML) | pytest, réponses au format réel | OK |
| Connecteur : hors zone ignoré, offres masquées, board en erreur / absent | pytest, `MockTransport` | OK |
| Découverte : identifiants candidats, sondage, mémorisation, relance | pytest + PostgreSQL | OK |
| Pré-filtrage (10 cas) | pytest | OK |
| Collecte ATS + tri + expiration d'une offre retirée | pytest + PostgreSQL | OK |
| API entreprises suivies (ajout trouvé / introuvable, désactivation) | pytest | OK |
| Front : filtre de tri, motifs, page entreprises | vitest | OK — 8 tests |
| **Découverte réelle** (liste de départ) | `make discover` | 148 testées → 59 boards (Greenhouse, Lever, Ashby) |
| **Collecte réelle** | `make collect` | 711 offres IDF reçues (1 614 hors IDF ignorées), 683 nouvelles, 23 regroupées, 5 doublons exacts ; **69 retenues**, 615 écartées ; 1 min 20 |
| Seconde collecte | `make collect` ×2 | 100 % inchangées (après correctif) |
| Vérification manuelle d'échantillons (25 retenues, 40 + 60 écartées) | lecture | Retenues pertinentes ; écartées conformes à D-15 (cas limites listés dans TASKS) |
| Recette navigateur : liste retenues, page Entreprises suivies | navigateur | OK |

## Phase 4b — 2026-12-14
| Test | Méthode | Résultat |
|---|---|---|
| Date de départ (prochain mardi 8 h 30) | pytest | OK |
| Calcul, cache par commune/arrondissement, pas d'itinéraire, 2ᵉ passage sans appel | pytest, `MockTransport` + PostgreSQL | OK |
| Tri : > 1 h 30 écartée avec motif, commune inconnue annotée | pytest | OK |
| Budget d'appels, quota atteint (429), clé absente | pytest | OK |
| Front : colonne trajet | vitest | OK |
| **Calcul réel PRIM** | `make collect` | **En attente** — clé PRIM non renseignée |

## Stratégie (phases suivantes)
pytest (unitaires + intégration sur PostgreSQL de test), fixtures réseau, CLI Claude mocké ; Vitest pour le front ; tests e2e Playwright ciblés.
