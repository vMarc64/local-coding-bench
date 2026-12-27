# Consignes du banc

Dépôt open source, pris tel quel au commit de base. Tes messages et ton résumé final sont en français ; le code et les commentaires suivent la langue du projet (anglais).

- Python et les dépendances sont dans le conteneur Docker nommé par la variable `BANC_CONTENEUR`. Ce dossier y est monté sur `/testbed`. Exemple : `docker exec -w /testbed "$BANC_CONTENEUR" python -m pytest -q tests/cli`.
- N'installe rien, n'appelle aucun service externe.
- Change le moins de choses possible ; garde le style du code existant.
