# JobHunter — Roadmap (proposition v0.1)

Principe : incréments **verticaux** — chaque phase livre un outil utilisable et testé. Validation utilisateur avant chaque phase.

| Phase | Contenu | Livrable utilisable | Dépend de | Statut |
|---|---|---|---|---|
| **0** | Cadrage, cahier des charges, roadmap | Specs validées | — | Terminé |
| **1** | Architecture, schéma BDD, contrats JSON, revue CGU Claude Code, décisions D-01→D-04 | ARCHITECTURE.md, DECISIONS.md, MCD | 0 | Terminé |
| **2** | Monorepo, Docker Compose (Postgres, API, front), Alembic, CI locale (lint+tests), doc d'installation | `docker compose up` → API + front vides | 1 | Terminé |
| **3** | Modèle d'offre, connecteur **France Travail**, ajout manuel, normalisation, déduplication, liste + détail des offres (UI minimale) | **Première valeur** : offres réelles, dédupliquées, consultables | 2 | Terminé (France Travail : accès API en attente) |
| **4** | Connecteurs **ATS** (Greenhouse, Lever, Ashby, Welcome Kit…), pré-filtrage par règles (CDI, IDF, temps de trajet ≤ 1 h 30 via IDFM), filtres UI, historique des collectes | Recherche multi-sources filtrée | 3 | En cours (4a terminée ; 4b trajets à faire) |
| **5** | Profil candidat (saisie manuelle), suivi des candidatures (kanban), dashboard KPI | Outil de suivi complet **sans IA** | 3 | À faire |
| **6** | Worker Claude Code CLI : file d'attente, lots, JSON strict, cache, quota, reprise, garde-fous API, optimisations O1–O7, calibrage sur jeu de référence | Pipeline IA robuste (testé avec CLI mocké + réel) | 4, 5 | À faire |
| **7** | Analyse & scoring, pondération configurable, affichage dans l'UI | Offres classées par pertinence | 6 | À faire |
| **8** | Génération lettre/message/réponses types, contrôle anti-invention, validation & versionnement | Candidatures préparées (Niveau 1) | 7 | À faire |
| **9** | Planification launchd pilotée depuis l'UI, commande `jobhunter run`, verrous, historique, sauvegardes | Mode automatique (1–2×/jour) | 6 | À faire |
| **10** | Connecteur alertes email (IMAP) + parseurs LinkedIn/WTTJ/Indeed/APEC/HelloWork | Couverture des plateformes fermées | 4 | À faire |
| **11** | Import CV PDF, versions de CV, historique profil, CV adapté (PDF) | Gestion CV complète | 8 | À faire |
| **12** | File de **validation groupée** ; dépôt automatique sur ATS publics (Greenhouse, Lever, Ashby) via Playwright ; envoi email ; lien + textes prêts pour plateformes fermées ; plafond, journal, preuves (D-12) | Candidatures envoyées après un clic de validation | 8, 9 | À faire |
| **13** | Durcissement : tests e2e, sécurité, perfs, statistiques avancées | Version 1.0 | toutes | À faire |
| **14** | Documentation finale, procédure de sauvegarde/restauration | Livraison | 13 | À faire |

**Jalons**
- **M1 (fin phase 5)** : outil d'agrégation + suivi utilisable au quotidien, sans IA.
- **M2 (fin phase 8)** : scoring + préparation de candidatures.
- **M3 (fin phase 11)** : couverture complète des sources et des CV.

**Ordre d'exécution** (D-12) : … 8 → 9 → **12** → 10 → 11 → 13 → 14.
- **M2bis (fin phase 12)** : collecte, scoring et candidatures automatiques ; intervention limitée à la validation groupée.
