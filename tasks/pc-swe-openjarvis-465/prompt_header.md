Tu travailles dans le dépôt open source **OpenJarvis** (Python). Un utilisateur a ouvert le rapport de bug ci-dessous (issue #297, recopiée telle quelle, en anglais). Corrige le problème dans le code du dépôt.

- Les dépendances du projet sont installées dans le conteneur Docker dont le nom est dans la variable d'environnement `BANC_CONTENEUR`. Ton dossier de travail y est monté sur `/testbed`. Pour lancer les tests : `docker exec -w /testbed "$BANC_CONTENEUR" python -m pytest -q tests/cli`.
- Tu peux ajouter ou modifier des tests. Des tests cachés vérifieront ensuite ton correctif.
- N'installe rien. Aucun accès à un modèle d'IA, à Ollama ou au réseau n'est nécessaire.
- Quand tu as fini, résume en quelques lignes la cause du bug et ce que tu as changé.

---

## Issue #297 : jarvis agents list Traceback
