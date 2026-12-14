# JobHunter — Décisions techniques

| ID | Date | Décision | Statut |
|---|---|---|---|
| D-01 | 2026-12-03 | Vite + React + TS + Tailwind (pas Next.js) | Validée |
| D-02 | 2026-12-03 | File d'attente PostgreSQL (`SKIP LOCKED`), pas de Celery/Redis/APScheduler | Validée |
| D-03 | 2026-12-03 | Pipeline et appels Claude exécutés sur l'hôte macOS, hors Docker | Validée |
| D-04 | 2026-12-03 | Monorepo | Validée |
| D-05 | 2026-12-03 | Usage de Claude Code conforme aux conditions (cf. ci-dessous) | Validée |
| D-06 | 2026-12-03 | Paramètres d'appel `claude -p` (O1) | Validée — à confirmer par test réel |
| D-07 | 2026-12-03 | Planification launchd + agent déclencheur `WatchPaths` | Validée |
| D-08 | 2026-12-03 | Python 3.12 géré par `uv` (le Mac n'a que Python 3.9 système) | Validée |
| D-09 | 2026-12-03 | Identifiants courts `o1…oN` et clés JSON courtes dans les échanges IA (O6) | Validée |
| D-10 | 2026-12-14 | Migration initiale = exécution de `db/schema.sql` ; modèles SQLAlchemy écrits à partir de la Phase 3 | Validée |
| D-11 | 2026-12-14 | Front exécuté et testé dans `node:22` (Docker) ; Node hôte non utilisé | Validée |
| D-12 | 2026-12-14 | Candidature automatisée avec validation groupée ; Phase 12 prévue, après la 9 | Validée |
| D-14 | 2026-12-14 | ATS : Greenhouse, Lever, Ashby (API publiques) ; Welcome Kit écarté ; offres hors IDF non stockées ; liste de départ + découverte | Proposée |
| D-15 | 2026-12-14 | Pré-filtrage : CDI (contrat non précisé conservé), intitulés de développement, IDF (lieu non précisé conservé) | Proposée |
| D-13 | 2026-12-14 | Recherche France Travail par code ROME M1805 + départements IDF + CDI ; doublons approchés : pg_trgm (titre) puis Jaccard de 5-grammes (description), en Python | Proposée |

## D-05 — Conformité Claude Code (source : code.claude.com/docs/en/legal-and-compliance, consulté le 2026-12-03)
- La connexion OAuth (abonnement) est destinée à l'« usage ordinaire » de Claude Code par l'abonné. Les limites annoncées supposent un **usage individuel ordinaire**.
- Interdit : proposer la connexion Claude.ai dans sa propre application à d'autres personnes, faire transiter des requêtes d'autres utilisateurs par un abonnement, **collecter/stocker/relayer les identifiants ou jetons de session**. Le SDK Agent dans un produit → clé API.
- Autorisé : un utilisateur connecté avec **son propre abonnement** au **binaire Claude Code non modifié**.
- **Conclusion** : JobHunter appelle le binaire `claude` officiel, sur le Mac de l'abonné, pour son seul usage, sans jamais lire ni copier les jetons. Conforme, sous réserve de rester dans un volume « ordinaire » : budget plafonné (quelques dizaines d'appels/jour), pas d'exécution continue.
- Pas de SDK Agent, pas de paquet `anthropic`.
- Risque suivi : la doc indique que `--bare` (qui n'utilise pas l'abonnement) « deviendra le comportement par défaut de `-p` dans une version future ». À surveiller à chaque mise à jour du CLI ; le test `jobhunter ai check` détectera la régression. Repli : épingler la version du CLI.

## D-06 — Paramètres `claude -p`
`--system-prompt-file` (remplace le prompt système par défaut), `--tools ""`, `--max-turns 1`, `--strict-mcp-config`, `--setting-sources project` depuis `ai-sandbox/` vide (aucun hook, plugin, CLAUDE.md, MCP utilisateur), `--disable-slash-commands`, `--no-session-persistence`, `--output-format json`, `--json-schema`, `--model`.
Exclu : `--bare` (exige une clé API).
À confirmer en Phase 6 (CLI non installé sur le Mac au 2026-12-03) : authentification conservée avec `--setting-sources project`, présence de `structured_output` dans la sortie, consommation d'un appel minimal.

## D-07 — Planification
launchd (`StartCalendarInterval`) plutôt que cron : rattrapage après veille, natif. Le bouton « Lancer » passe par un fichier déposé dans `data/run-requests/` surveillé par un agent launchd (`WatchPaths`) → aucun processus permanent, et l'API conteneurisée n'a pas besoin d'accéder à `claude`.
Inconvénient : installation des agents par `jobhunter schedule install` (une commande).

## D-08 — Python
Python 3.9 système trop ancien (FastAPI/SQLAlchemy 2 récents, typage). `uv` installe Python 3.12 dans le projet sans toucher au système.

## D-10 — Migration initiale
`0001` exécute `db/schema.sql` (référence validée en Phase 1) plutôt qu'une réécriture en opérations Alembic.
+ Aucune divergence possible avec le schéma testé ; pas de double maintenance.
− Pas d'autogénération sur cette révision. Les migrations suivantes seront écrites en Alembic classique, à partir des modèles SQLAlchemy introduits en Phase 3 ; `schema.sql` restera la photo de la v1.
La table `alembic_version` est placée dans un schéma `alembic` dédié, pour que `downgrade` (DROP SCHEMA public) fonctionne.

## D-11 — Node
Node hôte 20.11 trop ancien pour Vite 8 (exige `node:util.styleText`).
Option retenue : front lancé, linté et testé dans `node:22-alpine` (`make check-front`) → aucun changement sur le Mac.
Alternative écartée : mettre à jour Node sur l'hôte (impact sur les autres projets).

## D-12 — Candidature automatisée, validation groupée
Besoin : ne plus ajouter ni postuler manuellement.
Retenu : Phase 12 prévue (plus optionnelle), exécutée après la 9. Envoi automatique sur ATS publics et par email **après validation groupée** en un clic ; plateformes fermées = préparation + lien, dépôt humain.
+ Intervention réduite à quelques minutes/jour ; garde-fou contre hallucination, doublon, erreur de ciblage.
− Pas de zéro-clic. Certains formulaires ATS ont un CAPTCHA ou des champs spécifiques → bascule en dépôt manuel (taux réel mesuré en recette Phase 12).
Écarté : envoi sans validation (erreur irréversible chez le recruteur) ; automatisation LinkedIn/Indeed/WTTJ/APEC/HelloWork (CGU, risque de bannissement).

## D-13 — Collecte France Travail et dédoublonnage approché
- Recherche par **code ROME M1805** (Études et développement informatique) plutôt que par mots-clés : couvre tous les intitulés de développeur sans liste à maintenir. Mots-clés complémentaires possibles (`source.config.motsCles`). À vérifier au premier test réel : volume et pertinence ; si > 1 150 résultats, découper par département.
- Doublon approché : présélection SQL (même entreprise normalisée, même département, ±14 j, similarité de titre pg_trgm ≥ 0,6), puis confirmation par **Jaccard de 5-grammes de mots** sur la description (≥ 0,5). Plus simple que MinHash/simhash (aucune dépendance) et suffisant au volume attendu (quelques centaines d'offres/jour, ≤ 5 candidats comparés). Seuils dans la configuration.
- Doublon exact (même texte ou même URL de candidature) : la source est rattachée à l'offre existante ; doublon approché : offres distinctes dans un même groupe, séparables.

## D-14 — Connecteurs ATS
- **Greenhouse, Lever, Ashby** : API JSON publiques de lecture des job boards, sans clé. Formats vérifiés sur des boards réels le 2026-12-14.
- **Welcome Kit écarté** : son API exige une clé propre à chaque entreprise ; les pages WTTJ relèvent du scraping exclu. Couverture WTTJ → alertes email (Phase 10).
- **Offres hors Île-de-France non stockées** (comptées « hors zone ») : les grands groupes publient des centaines de postes internationaux ; les stocker n'apporte rien et alourdit la base. Les offres sans lieu précis ou en télétravail sont conservées.
- **Entreprises suivies** : liste de départ (`backend/jobhunter/data/ats_seed.txt`, ~150 entreprises tech IDF) + découverte depuis les entreprises des offres collectées + ajout manuel. Un nom est testé sur les 3 ATS avec 2–3 identifiants plausibles ; sondages mémorisés 90 jours (`ats_probe`).
- **Expiration** : une offre absente d'un board lu avec succès passe en « expirée » (historisé).
- Rythme : 0,5 s entre boards, 0,3 s entre sondages, User-Agent identifié.

## D-15 — Pré-filtrage déterministe
Règles (modifiables dans `search_criteria`, défauts dans `pipeline/prefilter.py`) :
- contrat CDI ; **contrat non précisé conservé** (fréquent sur les ATS anglophones, où « Full-time » ne dit pas CDI) ;
- intitulé de **développement** (développeur, *software/backend/frontend/fullstack… engineer*, ingénieur logiciel…) ; exclus : stage, alternance, freelance, sales, manager, designer, support… ;
- département IDF ; lieu non précisé ou télétravail conservés avec remarque.
Les offres écartées restent consultables (filtre « Écartées ») avec leurs motifs ; les ajouts manuels sont toujours retenus.
À ajuster après retour utilisateur : DevOps, SRE, data engineer, engineering manager sont **écartés** par défaut.
