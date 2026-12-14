# JobHunter — Sources et restrictions

| Source | Méthode | Accès | Restrictions | Phase | Statut |
|---|---|---|---|---|---|
| France Travail | API Offres d'emploi v2 (OAuth2 client credentials) | Compte gratuit francetravail.io | Quotas d'appels de l'API ; réutilisation selon la licence des offres ; certaines offres partenaires sans lien direct ; 1 150 résultats max par recherche | 3 | Développé — **accès sous conditions** : demande à envoyer (formulaire francetravail.io) ; repli : alertes email (Phase 10) |
| Greenhouse | `boards-api.greenhouse.io/v1/boards/{slug}/jobs` | Public, sans clé | Rate limit raisonnable | 4 | Terminé |
| Lever | `api.lever.co/v0/postings/{slug}` | Public | idem | 4 | Terminé |
| Ashby | `api.ashbyhq.com/posting-api/job-board/{slug}` | Public | idem | 4 | Terminé |
| Welcome Kit (WTTJ) | API réservée aux entreprises (clé) | — | Écarté (D-14) → alertes email WTTJ (Phase 10) | — | Exclu |
| IDFM PRIM (trajets) | API itinéraires (Navitia) `marketplace/v2/navitia/journeys`, en-tête `apikey` | Clé gratuite PRIM | 1 000 appels/jour (palier gratuit) ; cache par commune | 4 | Développé — test réel en attente de clé |
| LinkedIn, WTTJ, Indeed, APEC, HelloWork | Alertes email (IMAP, boîte dédiée) | Mot de passe d'application | **Aucun scraping** (CGU, anti-bot) | 10 | À faire |
| Manuel | Formulaire URL + texte | — | — | 3 | À faire |
| EURES | — | Réservé partenaires | Exclu | — | Exclu |

Règles : respect robots.txt et CGU, User-Agent identifié, aucun contournement de CAPTCHA/connexion/anti-bot. Endpoints ATS et quotas à revérifier au moment de l'implémentation.
