# JobHunter — Cahier des charges (Phase 0)

Statut : **Terminé** (validé le 2026-12-03)
Version : 0.4 — 2026-12-14 (candidature assistée prévue, validation groupée : §6.6, D-12)

---

## 1. Synthèse du besoin

Application web **personnelle, mono-utilisateur, auto-hébergée** qui :
1. collecte des offres d'emploi tech (backend / fullstack / web / Python / Node / PHP / Java) depuis des sources **autorisées** ;
2. les normalise et déduplique dans PostgreSQL ;
3. les fait analyser et scorer **par lots** par Claude Code CLI (abonnement, sans API) ;
4. prépare des candidatures fidèles au profil réel ;
5. suit le pipeline de candidature jusqu'à l'entretien.

Principe directeur : **le système fonctionne sans Claude** (collecte, recherche, suivi). Claude est un enrichissement asynchrone, jamais un point de défaillance.

---

## 2. Remises en question (propositions du chef de projet)

| # | Point du brief | Problème | Proposition |
|---|---|---|---|
| R1 | Scraping LinkedIn / Indeed / WTTJ / APEC | CGU interdisent l'extraction automatisée ; anti-bot actifs ; risque de bannissement du compte personnel | **Import des alertes email** (parsing des mails d'alerte) + **ajout manuel par URL/collage**. Pas de scraping de ces plateformes. |
| R2 | Niveau 3 « envoi automatique » | Aucune plateforme majeure n'autorise explicitement la soumission automatisée par un tiers | Niveau 3 **limité aux candidatures par email** (envoi depuis votre boîte, après validation). Niveau 2 (préremplissage Playwright, clic final humain) uniquement sur ATS à formulaires simples. |
| R3 | Celery/Redis implicites pour les tâches async | Infra lourde pour un usage mono-utilisateur | **File d'attente dans PostgreSQL** (`SELECT … FOR UPDATE SKIP LOCKED`) + **APScheduler** dans un worker. Zéro service supplémentaire. |
| R4 | Claude Code dans Docker | L'authentification abonnement est liée à la session de login CLI ; dans un conteneur c'est fragile | **Worker IA exécuté sur l'hôte** (process Python lancé hors Docker, ou conteneur montant `~/.claude` — à trancher en Phase 1, cf. D-03). |
| R5 | 15 phases séquentielles | Valeur utilisable tardive (dashboard en phase 6, IA en phase 8) | Réorganisation en **incréments verticaux** livrant un outil utilisable dès le 2ᵉ incrément (cf. ROADMAP.md). |
| R6 | Cron système | Doublon avec le scheduler applicatif | Planification **gérée par l'application** (APScheduler persistant en base, éditable depuis l'UI). |
| R7 | Authentification / permissions | Mono-utilisateur local | Écoute sur `127.0.0.1` uniquement + mot de passe unique hashé (argon2) si exposition réseau. Pas de gestion de rôles. |

---

## 3. Faisabilité : Claude Code avec abonnement, sans API

### 3.1 Mécanisme
- Appel non interactif : `claude -p "<prompt>" --output-format json` depuis Python via `subprocess` (timeout, capture stdout/stderr, code retour).
- Données d'entrée passées par **stdin** ou fichier temporaire (pas en argument : limites de taille, échappement).
- Sortie : enveloppe JSON du CLI (champ `result`, `is_error`, coût/usage indicatif, `session_id`) ; le contenu métier est un JSON validé côté Python par **Pydantic** contre un schéma strict. Option `--json-schema` à vérifier selon la version installée du CLI (sinon validation + 1 relance corrective).
- Mode restreint : `--allowedTools ""` / aucun outil (Claude n'a besoin ni de Bash ni d'accès fichiers pour analyser), `--max-turns 1`, `--model` configurable.

### 3.2 Garde-fous de facturation (contrainte absolue)
- Le worker **refuse de démarrer** si `ANTHROPIC_API_KEY` (ou `ANTHROPIC_AUTH_TOKEN`, `CLAUDE_CODE_USE_BEDROCK/VERTEX`) est présent dans l'environnement : sinon le CLI basculerait sur la facturation API.
- Aucune dépendance `anthropic` dans `requirements` (test automatisé qui le vérifie).

### 3.3 Conditions d'utilisation (à confirmer par vous)
- Utiliser Claude Code en mode `-p` pour **vos propres scripts, à usage personnel**, avec votre abonnement Pro/Max relève de l'usage prévu de Claude Code.
- **Ne sont pas permis** : revendre/partager l'accès, l'exposer à d'autres utilisateurs, construire un produit tiers reposant sur l'authentification abonnement (pour cela Anthropic impose l'API).
- Les limites d'usage s'appliquent (fenêtres glissantes de ~5 h + plafonds hebdomadaires selon le plan). Un usage automatisé intensif et continu peut être restreint.
- ➜ Action Phase 1 : relire les CGU/Usage Policy et la doc Claude Code en vigueur à la date du développement et consigner la conclusion dans `DECISIONS.md`.

### 3.4 Conception imposée par ces contraintes
- **Budget IA** configurable : N appels max par exécution / par jour ; lots de K offres (ex. 5–10) par appel.
- **Pré-filtrage déterministe** avant Claude (mots-clés, exclusions, localisation, contrat) : seules les offres plausibles consomment du quota. Estimation : réduction de 60–80 % des appels.
- **Cache** : hash du contenu pertinent de l'offre + hash du profil + version du prompt → pas de réanalyse si inchangé.
- **Détection de quota** : motifs d'erreur « usage limit » / codes retour → état `QUOTA_REACHED`, report automatique (backoff jusqu'à la réinitialisation annoncée), aucune perte de tâche.
- **Reprise** : chaque tâche a un état (`pending → running → done | failed | deferred`), un verrou avec expiration (lease) et un compteur de tentatives.

### 3.5 Optimisation de la consommation (sans perte de qualité)
| # | Mesure | Détail |
|---|---|---|
| O1 | **Contexte d'exécution vide** | `claude -p` lancé depuis un répertoire dédié sans `CLAUDE.md`, `--strict-mcp-config` sans serveur MCP, sans hooks/plugins ni réglages utilisateur (`--setting-sources` restreint, à vérifier selon version). Mesurer les tokens d'un appel « à vide » en Phase 6. |
| O2 | **Modèle adapté à la tâche** | Modèle léger (Haiku/Sonnet, configurable) pour triage et scoring ; modèle le plus capable réservé à la génération de candidatures. |
| O3 | **Analyse en deux passes** | Passe 1 : triage sur titre + compétences + extrait → `{"offer_id","go":bool,"reason"≤80 car.}`. Passe 2 (analyse complète §6.3) uniquement pour les offres `go=true`. |
| O4 | **Nettoyage sémantique des descriptions** | Suppression déterministe des blocs présentation entreprise / avantages / mentions légales / EEO ; conservation missions, prérequis, stack, conditions. Plafond appliqué après nettoyage. |
| O5 | **Préfixe de prompt stable** | Ordre fixe : instructions → profil résumé → offres. Instructions et profil identiques d'un appel à l'autre pour bénéficier du cache de prompt. |
| O6 | **Sortie contrainte et compacte** | Schéma imposé (`--json-schema` si disponible), clés courtes, listes plafonnées (ex. 8 compétences, 4 pros/cons), aucun texte hors JSON. Objectif : zéro relance pour JSON invalide. |
| O7 | **Taille de lot bornée** | 5–10 offres par appel (configurable). En cas d'échec de validation d'un lot, relance uniquement des offres invalides. |

**Protocole de calibrage (Phase 6)** : jeu de référence d'≈ 30 offres annotées manuellement par l'utilisateur ; comparaison scores/catégories et tokens consommés pour chaque réglage (taille de lot, modèle, longueur de description). Réglages retenus consignés dans `DECISIONS.md`. Critère : écart de catégorie ≤ 1 niveau sur ≥ 90 % des offres par rapport à la référence.

**Conclusion : faisable**, à condition d'accepter un traitement **différé et plafonné** (dizaines à quelques centaines d'offres analysées/jour, pas des milliers).

---

## 4. Sources d'offres — fiches techniques

Légende difficulté : ★ facile → ★★★★ très difficile. « Autorisé » = méthode compatible avec CGU.

| Source | API officielle | RSS / alertes | Méthode retenue | Difficulté | Fiabilité | Lien candidature direct | Priorité |
|---|---|---|---|---|---|---|---|
| **France Travail** | Oui — API « Offres d'emploi v2 » (francetravail.io, OAuth2 client credentials, gratuite, quotas) | Alertes email | **API** | ★ | Bonne (champs structurés, ROME) ; agrège aussi des offres partenaires | Souvent (URL origine/partenaire) | **P1** |
| **ATS publics** (Greenhouse, Lever, Ashby, SmartRecruiters, Workable, Recruitee, Welcome Kit) | Oui — endpoints JSON publics de job boards par entreprise | — | **API par entreprise** (liste d'entreprises cibles configurée) | ★★ | Très bonne (source primaire) | Oui | **P1** |
| **Adzuna** | Oui — API gratuite avec clé, couvre la France | — | API | ★ | Moyenne (agrégateur, descriptions tronquées) | Redirection | P2 |
| **LinkedIn Jobs** | Non (API Jobs réservée partenaires) | Alertes email | **Parsing alertes email** + ajout manuel | ★★ (email) | Moyenne (description à compléter manuellement ou via lien) | Lien vers l'offre | P2 |
| **Welcome to the Jungle** | Non publique | Alertes email | **Alertes email** ; beaucoup d'entreprises WTTJ ont un job board Welcome Kit public (→ connecteur ATS) | ★★ | Bonne | Oui (via ATS) | P2 |
| **Indeed** | Non (Publisher API fermée) | Alertes email | **Alertes email** | ★★ | Moyenne | Lien Indeed | P3 |
| **APEC** | Non publique | Alertes email | **Alertes email** | ★★ | Bonne (cadres) | Lien APEC | P3 |
| **HelloWork** | Non publique | Alertes email | **Alertes email** | ★★ | Moyenne | Lien | P3 |
| **EURES** | Accès API réservé aux partenaires | Recherche web | Hors périmètre (offres FR déjà via France Travail) | ★★★★ | — | — | Exclu |
| **Sites carrières (hors ATS connu)** | Non | Parfois RSS | Ajout manuel par URL ; extraction HTML ponctuelle seulement si robots.txt et CGU le permettent | ★★★ | Variable | Oui | P3 |
| Remotive / Himalayas / We Work Remotely | Oui (API/RSS publics) | RSS | API/RSS (si télétravail international visé) | ★ | Bonne | Oui | Optionnel |

**Règles transverses** : respect `robots.txt` et quotas ; User-Agent identifié ; rate limiting par connecteur ; **aucun contournement** de CAPTCHA, login, anti-bot ; pas d'utilisation de vos identifiants LinkedIn/Indeed dans un navigateur automatisé.

**Connecteur « Email »** : lecture IMAP d'un dossier/label dédié (ex. `JobHunter/Alertes`), parseurs par expéditeur. Recommandation : mot de passe d'application IMAP, stocké chiffré. Fragilité : les gabarits d'emails changent → tests sur fixtures + alerte si un parseur ne trouve plus rien.

**Connecteur « Manuel »** : formulaire (URL + collage du texte) ; Claude peut structurer le texte collé (en file d'attente).

---

## 5. Périmètre fonctionnel

### 5.1 MVP — indispensable
| ID | Fonctionnalité |
|---|---|
| F01 | Connecteurs France Travail (API) et ATS publics |
| F02 | Ajout manuel d'une offre (URL + texte) |
| F03 | Modèle d'offre normalisé, stockage PostgreSQL |
| F04 | Déduplication (exacte + approximative) avec regroupement multi-sources |
| F05 | Pré-filtrage par règles (mots-clés inclus/exclus, lieu, contrat, télétravail) |
| F06 | Profil candidat saisi manuellement (formulaire structuré) |
| F07 | Analyse/scoring Claude par lots, JSON strict, cache, reprise, gestion quota |
| F08 | Liste des offres + filtres + détail (avec analyse) |
| F09 | Suivi des candidatures (statuts : à postuler, postulée, relance, entretien, refus, offre) |
| F10 | Génération lettre de motivation + message d'accompagnement, édition et validation |
| F11 | Lancement manuel des traitements + historique des exécutions |
| F12 | Planification configurable + verrou anti-exécution simultanée |
| F13 | Dashboard KPI de base |

### 5.2 Secondaire (après MVP)
F20 Connecteur alertes email (LinkedIn, WTTJ, Indeed, APEC, HelloWork) · F21 Import CV PDF + extraction (pypdf ; structuration par Claude) · F22 Versions de CV + historique du profil · F23 CV adapté à l'offre (génération HTML → PDF) · F24 Réponses types formulaires · F25 Pondération du scoring configurable dans l'UI · F26 Détection d'offres expirées · F27 Historique des changements d'offre · F28 Statistiques avancées · F29 Notifications d'échec (email ou ntfy) · F30 Sauvegardes PostgreSQL automatiques · F31 Connecteur Adzuna.

### 5.3 Optionnel / sous conditions
F40 et F41 déplacées au périmètre prévu (Phase 12, §6.6).

### 5.4 Jugé irréaliste ou exclu
- Scraping LinkedIn / Indeed / WTTJ / APEC / HelloWork (CGU + anti-bot).
- Candidature automatique sur LinkedIn « Candidature simplifiée » ou Indeed (interdit, risque de bannissement).
- Analyse IA illimitée/temps réel de toutes les offres (quota abonnement).
- Intégration EURES API.
- Résolution de CAPTCHA, quelle qu'en soit la forme.

---

## 6. Spécifications fonctionnelles détaillées

### 6.1 Modèle d'offre normalisé (`job_offer`)
`id`, `source`, `source_id`, `title_raw`, `title_normalized`, `title_family` (backend, fullstack…), `company_raw`, `company_normalized`, `description` (texte nettoyé), `skills_extracted[]`, `location_raw`, `city`, `postcode`, `region`, `country`, `remote_mode` (on-site/hybride/full remote/inconnu), `contract_type` (CDI, CDD, freelance, alternance, stage, inconnu), `salary_min`, `salary_max`, `salary_period`, `experience_min_years`, `published_at`, `collected_at`, `updated_at`, `expires_at`, `status` (active, expirée, archivée), `original_url`, `apply_url`, `content_hash`, `dedup_group_id`, `raw_payload` (JSONB, pour retraitement).

Tables associées : `job_offer_source` (une offre, plusieurs sources), `job_offer_history` (diff des champs), `collection_run`, `collection_error`.

### 6.2 Déduplication
1. **Exacte** : même `source` + `source_id`, ou même `apply_url` canonicalisée.
2. **Approximative** : même `company_normalized` + similarité de titre (trigram `pg_trgm` ≥ seuil) + même ville + publication à ±14 j ; puis similarité de description (MinHash/simhash) pour confirmer.
3. Les doublons sont **regroupés** (offre maîtresse + sources), jamais supprimés. Fusion/scission manuelle possible dans l'UI.

### 6.3 Analyse Claude — contrat JSON (v1)
```json
{
  "offer_id": "uuid",
  "score": 0,
  "category": "tres_pertinente|pertinente|a_examiner|peu_pertinente|non_pertinente",
  "sub_scores": {"skills": 0, "experience": 0, "location": 0, "preferences": 0},
  "matched_skills": ["..."],
  "missing_skills": [{"skill": "...", "importance": "requise|souhaitee"}],
  "experience_required": "texte court ou null",
  "experience_fit": "texte court",
  "location_fit": "texte court",
  "preferences_fit": "texte court",
  "pros": ["..."],
  "cons": ["..."],
  "recommendation": "postuler|examiner|ignorer",
  "justification": "≤ 400 caractères, factuel",
  "injection_suspected": false
}
```
- Score final = **pondération calculée côté Python** à partir des `sub_scores` (poids configurables) → reproductible et modifiable sans réappeler Claude.
- Une compétence `souhaitee` manquante ne peut pas, seule, faire passer une offre en `non_pertinente`.
- Données envoyées : description tronquée/nettoyée (≈ 3–4 k caractères max), profil **résumé** (pas le CV complet).
- Réanalyse si et seulement si : `content_hash` de l'offre, hash du profil ou version du prompt change.

### 6.4 Sécurité IA (prompt injection)
- Offres encadrées dans des balises délimitées et déclarées « données non fiables » dans le prompt système.
- Claude lancé **sans outils** (pas de Bash, fichiers, web) → une injection ne peut déclencher aucune action.
- Validation stricte du JSON ; tout champ hors schéma rejeté ; `injection_suspected` remonté dans l'UI.
- Les documents générés ne sont jamais envoyés sans validation humaine.

### 6.5 Génération de candidatures
- Entrées : profil structuré (source de vérité unique), offre, analyse.
- Sorties : lettre, message court, réponses types, sélection d'expériences pertinentes, CV adapté (réordonnancement/mise en avant **uniquement** d'éléments existants).
- **Contrôle anti-invention** : Claude doit citer, pour chaque affirmation, l'élément du profil source (ID) ; un contrôle Python vérifie que compétences/entreprises/diplômes mentionnés existent dans le profil → avertissement sinon.
- États : brouillon → modifié → validé → utilisé. Versionnement des documents.

### 6.6 Automatisation des candidatures (v0.4, D-12)
Objectif : aucune saisie manuelle ; l'intervention humaine se limite à une **validation groupée**.

| Niveau | Comportement | Par défaut |
|---|---|---|
| 1 | Préparation seule (lettre, réponses, CV adapté) | **Activé** |
| 2 | ATS à formulaire public (Greenhouse, Lever, Ashby) : après validation, remplissage **et soumission** automatiques (Playwright) | Activé par ATS après recette |
| 3 | Candidature par email depuis votre compte (SMTP) après validation | Activé après recette |
| — | Plateformes fermées (LinkedIn, Indeed, WTTJ, APEC, HelloWork) : préparation + lien direct ; **dépôt par vous** (CGU) | Toujours |

**Validation groupée** : une file « Candidatures prêtes » ; pour chacune, aperçu (offre, score, lettre, réponses, canal). Actions : tout valider, valider la sélection, modifier, rejeter. Rien n'est envoyé sans passage par cette file.

Toujours : journal des actions et capture de la page de confirmation ; détection « déjà postulé » (par `dedup_group_id` + entreprise) ; plafond quotidien d'envois ; arrêt et bascule en dépôt manuel si CAPTCHA, connexion ou champ non reconnu ; aucun contournement d'anti-bot.

### 6.7 Dashboard — pages
1 Tableau de bord · 2 Offres · 3 Détail offre · 4 Profil · 5 CV · 6 Candidatures (kanban) · 7 Préparation · 8 Sources · 9 Critères de recherche · 10 Automatisation & planification · 11 Historique des traitements · 12 Statistiques.
KPI : offres collectées, nouvelles (24 h/7 j), pertinentes, en attente d'analyse, candidatures préparées/envoyées, réponses, entretiens, taux de réponse et de transformation.
Filtres : techno, intitulé, entreprise, lieu, télétravail, contrat, salaire, score, date, source, statut.

### 6.8 Orchestration
- Pipeline : `collect → normalize → dedup → prefilter → enqueue_analysis → analyze (Claude) → notify`.
- Chaque étape idempotente, relançable seule depuis l'UI.
- Verrou global par type de job (advisory lock PostgreSQL).
- Planifications : expressions cron éditables (ex. `0 8 * * 1-5`), activation/désactivation, prochaine exécution affichée.

---

## 7. Exigences non fonctionnelles
- **Sécurité** : secrets dans `.env` (non versionné) ; identifiants IMAP/SMTP/API chiffrés en base (Fernet, clé hors base) ; requêtes paramétrées (SQLAlchemy) ; validation Pydantic de toutes les entrées ; API liée à `127.0.0.1`.
- **RGPD (perso)** : données locales uniquement ; export/suppression du profil ; les données envoyées à Claude sont minimisées.
- **Robustesse** : le backend et le dashboard restent fonctionnels si Claude est indisponible.
- **Observabilité** : logs structurés JSON, table `job_run` (durée, résultat, erreurs).
- **Qualité** : pytest (unitaires + intégration avec PostgreSQL de test), fixtures de réponses API/emails, mock du CLI Claude ; Vitest/Playwright pour le front (tests e2e ciblés) ; ruff + mypy, eslint.
- **Sauvegarde** : `pg_dump` quotidien, rotation 14 j.
- **Performance** : cible 10 k offres en base, liste filtrée < 500 ms.

---

## 8. Stack — validation et ajustements
| Brique | Choix | Commentaire |
|---|---|---|
| Front | Next.js + React + TS + Tailwind (+ shadcn/ui, TanStack Query) | OK. Alternative plus légère : Vite + React (pas de SSR utile ici) — à trancher D-01 |
| Back | FastAPI + SQLAlchemy 2 + Alembic + Pydantic v2 | OK |
| BDD | PostgreSQL 16 + `pg_trgm` | OK |
| Tâches | File PostgreSQL + APScheduler | Remplace Celery/Redis (R3) |
| HTTP | httpx | Pour les API |
| Extraction | BeautifulSoup / selectolax ; pypdf | OK |
| Navigateur | Playwright (Niveau 2 uniquement) | Pas pour la collecte |
| IA | Claude Code CLI (`claude -p`) | Worker hôte (R4) |
| Infra | Docker Compose (db, api, front) + worker IA hôte | |

---

## 9. Risques
| Risque | Prob. | Impact | Mitigation |
|---|---|---|---|
| Évolution des CGU/limites Claude Code | Moy. | Élevé | IA découplée, fonctionnement dégradé sans IA, revue CGU à chaque phase IA |
| Quota abonnement atteint | Élevée | Moy. | Pré-filtrage, lots, cache, report automatique |
| Changement de format des emails d'alerte | Élevée | Moy. | Parseurs testés sur fixtures, alerte « 0 offre extraite » |
| Changement/fermeture d'un endpoint ATS ou France Travail | Faible | Moy. | Connecteurs indépendants, tests de contrat |
| Faux positifs/négatifs de déduplication | Moy. | Faible | Regroupement réversible, seuils configurables |
| Hallucination dans les candidatures | Moy. | Élevé | Profil source de vérité, contrôle anti-invention, validation humaine obligatoire |
| Prompt injection dans les annonces | Moy. | Moy. | Claude sans outils, JSON strict, flag d'alerte |
| Bannissement compte plateforme | Faible (si règles suivies) | Élevé | Aucune automatisation sur comptes LinkedIn/Indeed |
| Dérive de périmètre | Élevée | Moy. | Phasage strict, MVP figé |

---

## 10. Critères d'acceptation de la Phase 0
- [ ] Ce cahier des charges est validé (ou amendé) par vous.
- [ ] Les réponses aux questions ouvertes (§11) sont intégrées.
- [ ] Les décisions D-01 à D-04 sont tranchées.
- [ ] La roadmap (ROADMAP.md) est validée.

---

## 11. Questions ouvertes

**Profil & recherche**
1. Années d'expérience et niveau visé (junior / confirmé / senior / lead) ?
2. Stack principale maîtrisée vs. stacks « acceptables » (ex. Java : vous le pratiquez ou c'est une ouverture) ?
3. Localisation(s) et rayon ; télétravail souhaité (full remote, hybride N j) ; ouverture à l'étranger ?
4. Contrats : CDI seulement ? Freelance/portage ? Alternance ?
5. Salaire minimal (ou TJM) ; offres sans salaire affiché : incluses ?
6. Exclusions : ESN/SSII, secteurs, entreprises, intitulés (ex. « stage », « lead ») ?
7. Langue des candidatures : français seulement, ou anglais aussi ?

**Sources**
8. Avez-vous déjà des alertes email actives (LinkedIn, WTTJ, Indeed, APEC, HelloWork) ? Quelle messagerie (Gmail, Outlook, autre) — accès IMAP possible ?
9. Liste d'entreprises cibles pour les connecteurs ATS ?
10. OK pour créer un compte développeur francetravail.io (gratuit) ?

**Claude**
11. Plan d'abonnement : Pro, Max 5x ou Max 20x ? (dimensionne le budget d'analyse)
12. Volume visé d'offres analysées par jour ?
13. Acceptez-vous que le worker IA tourne sur votre machine (session Claude Code connectée), donc que l'analyse n'ait lieu que quand la machine est allumée ?

**Hébergement & usage**
14. Où tourne l'app : votre Mac uniquement, ou un serveur/NAS accessible à distance ?
15. Notifications souhaitées : email, ntfy/Telegram, aucune ?
16. Niveau 2/3 : réellement souhaités, ou Niveau 1 (préparation) suffit pour commencer ?
17. Dépôt Git : GitLab ou GitHub ? Emplacement du projet sur disque ?

> Questions 1–17 : répondues, voir §12. Restent ouvertes : Q-A à Q-D (§12.5).

**Décisions techniques (tranchées en §12.4)**
- **D-01** Next.js vs Vite+React — *Reco : Vite+React* (SPA locale, moins de complexité, build plus simple) ; Next.js si vous voulez explicitement l'écosystème Next.
- **D-02** File PostgreSQL + APScheduler vs Celery+Redis — *Reco : PostgreSQL* (moins d'infra, transactions atomiques).
- **D-03** Worker IA sur l'hôte vs conteneur montant `~/.claude` — *Reco : hôte* (auth plus fiable, pas de credentials dans une image).
- **D-04** Monorepo (`backend/`, `frontend/`, `worker/`, `docs/`) — *Reco : oui.*

---

## 12. Réponses utilisateur et décisions (v0.2)

### 12.1 Profil cible (source : CV fourni + réponses)
- Intitulé : Développeur Back-End & Full-Stack — PHP 8+/Symfony.
- Expérience : 3 ans (dont alternance). Diplôme Bac+5 Concepteur Développeur d'Applications (OpenClassrooms), TP Développeur Web & Web Mobile (HumanBooster), CS50 Python (Harvard Online).
- Maîtrise : PHP 8+ (Symfony, POO), API REST/JSON, MVC, SQL (MySQL, MariaDB, PostgreSQL), JavaScript, HTML5, CSS3/SASS, Git (GitHub/GitLab), Docker, CI/CD, Linux, Apache/Nginx, Agile (Scrum/Kanban), SEO technique / Core Web Vitals.
- Connaissance (à conserver, pondération réduite) : Python, React, Node.js.
- Langues : français (maternelle), anglais C1.
- Profil ouvert à l'apprentissage de nouveaux langages → une techno principale absente **n'élimine pas** une offre ; elle baisse le sous-score `skills`.
- Données de contact du CV : **non stockées dans les documents du projet**, uniquement dans la base locale (profil).

### 12.2 Critères de recherche
| Critère | Valeur |
|---|---|
| Postes | Tous les postes de développement (backend, fullstack, web, software engineer, PHP, Python, Node, Java…) |
| Séniorité | **Aucun filtre** (junior → senior/lead acceptés) ; l'écart d'expérience influence uniquement le sous-score `experience` |
| Zone | Île-de-France uniquement |
| Trajet | ≤ 1 h 30 en transports en commun depuis Levallois-Perret |
| Télétravail | Indifférent (information affichée, pas un filtre) |
| Contrat | **CDI uniquement** |
| Exclusions | Stage, alternance, CDD, freelance |
| Salaire | Pas de minimum ; offres sans salaire incluses |
| Langue des candidatures | Français ou anglais selon la langue de l'offre |

**Nouvelle fonctionnalité F14 — filtre temps de trajet** : pré-filtre déterministe en 2 temps : (1) département ∈ IDF (75, 77, 78, 91, 92, 93, 94, 95) ; (2) temps de trajet calculé via l'API d'itinéraires d'Île-de-France Mobilités (PRIM / Navitia, gratuite avec clé — conditions à vérifier en Phase 1), **mis en cache par commune** (≈ 1 300 communes IDF max → quelques centaines d'appels au total, une seule fois). Offre sans localisation précise → conservée, marquée « trajet inconnu ». Aucun token Claude consommé.

### 12.3 Exploitation
- Hébergement : **ce Mac uniquement**. Pas d'accès distant.
- Notifications : **aucune** (F29 supprimée). Les échecs sont visibles dans le backoffice (Historique des traitements).
- Dépôt : **GitHub personnel, privé**.
- Exécution : **pas de processus permanent**. Le pipeline (collecte → … → analyse) est lancé :
  - manuellement (bouton dans le backoffice ou commande `jobhunter run`) ;
  - ou automatiquement 1 à 2 fois par jour à heure fixe.
- Planification : **launchd** (planificateur natif macOS) plutôt que cron — il rattrape une exécution manquée si le Mac était en veille. Le backoffice affiche et modifie les horaires ; la commande `jobhunter schedule install` (re)génère l'agent launchd. Remplace APScheduler (R6 révisé).
- Au déclenchement : la commande démarre la base si nécessaire (`docker compose up -d db`), exécute le pipeline, écrit le journal, puis s'arrête.

### 12.4 Décisions
| ID | Décision | Statut |
|---|---|---|
| D-01 | **Vite + React + TS + Tailwind** (remplace Next.js) | Validée |
| D-02 | **File d'attente PostgreSQL** (pas de Celery/Redis) ; pas d'APScheduler, déclenchement launchd/manuel | Validée |
| D-03 | **Worker IA sur l'hôte (macOS), hors Docker** — voir justification ci-dessous | Validée |
| D-04 | **Monorepo** (`backend/`, `frontend/`, `worker/`, `docs/`) | Validée |

**D-03 — explication.** Claude Code stocke votre connexion d'abonnement dans le trousseau macOS. Un conteneur Docker (Linux) n'y a pas accès : il faudrait s'y reconnecter et y copier des identifiants, ce qui est fragile et moins sûr. Puisque le pipeline est lancé ponctuellement sur ce Mac, le plus simple est que la commande `jobhunter run` soit un script Python exécuté directement sur le Mac (environnement virtuel `uv`), qui appelle `claude` comme vous le feriez dans un terminal. Docker ne garde que PostgreSQL (et optionnellement l'API/le front). Inconvénient : Python doit être installé sur le Mac — déjà le cas, géré par `uv`.

### 12.5 Alertes email
**Oui, une adresse dédiée est recommandée** :
- pas de pollution de la boîte personnelle ;
- l'application n'a accès (IMAP, mot de passe d'application) qu'à cette boîte → risque limité en cas de fuite ;
- parseurs plus fiables (seules des alertes y arrivent).
Recommandation : un compte Gmail dédié (IMAP + mot de passe d'application, nécessite la validation en 2 étapes) ou une adresse iCloud supplémentaire. Les alertes sont à créer sur LinkedIn, WTTJ, Indeed, APEC, HelloWork avec les critères du §12.2.

### 12.6 Questions restantes — répondues
- **Q-A** Disponibilité : **16 décembre 2026**.
- **Q-B** Expériences confirmées : ALTIPARC mars 2024 → mars 2025 (alternance) ; COQPIT mars 2025 → déc. 2026 (alternance).
- **Q-C** Critère : solution la plus simple et la moins coûteuse → **D-03 validée : worker sur l'hôte macOS, hors Docker.**
- **Q-D** Pas d'entreprise cible → **découverte automatique** : les entreprises IDF repérées dans les offres collectées sont testées contre les endpoints publics des ATS (Greenhouse, Lever, Ashby, Welcome Kit…) ; celles qui répondent sont ajoutées à la liste suivie, modifiable dans l'UI.

**Phase 0 : plus aucune question ouverte. Document prêt pour validation.**
