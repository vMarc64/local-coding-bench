Cette tâche vient du banc public Terminal-Bench 3. L'énoncé d'origine, en anglais, est recopié plus bas sans changement, à une phrase près : la limite de temps a été retirée.

Ton dossier de travail, c'est l'app elle-même. Il est monté sur `/app` dans le conteneur Docker dont le nom est dans la variable d'environnement `BANC_CONTENEUR`. Tu peux modifier les fichiers directement dans ton dossier, mais pour lancer Bun il faut passer par le conteneur, par exemple `docker exec "$BANC_CONTENEUR" bun run release` ou `docker exec "$BANC_CONTENEUR" bun dist/client-entry.js`. Bun n'est pas installé sur la machine. N'installe rien dans le conteneur et ne relance pas le conteneur. Dans l'énoncé ci-dessous, `/app` désigne ton dossier de travail.

Quand tu as fini, résume en quelques lignes ce que tu as changé et pourquoi.

---
