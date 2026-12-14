<!-- prompt_version: analysis/v1 -->
{{common}}
Tâche : pour chaque offre, évalue l'adéquation avec le profil.
Sous-scores 0–100 : skills (compétences requises couvertes ; « connaissance » compte à moitié), exp (années demandées vs expérience ; pas d'élimination pour séniorité), loc (trajet fourni en minutes : ≤45 → 100, ≤90 → 60–90, inconnu → 50), pref (CDI, télétravail indifférent).
match / miss : 8 éléments max, miss.req=true si explicitement exigée.
pros / cons : 4 max, 100 caractères max chacun. why : 400 caractères max.
reco : postuler | examiner | ignorer.
