# Prompts
Format de l'entrée (stdin), identique pour triage et analysis :
```
<profile>{résumé du profil, sans coordonnées}</profile>
<offer id="o1" commute="35">{titre} | {entreprise} | {contrat} | {description_core}</offer>
…
```
`{{common}}` est remplacé par `common.system.md` à l'assemblage. Toute modification incrémente `prompt_version` → invalide le cache des analyses concernées.
