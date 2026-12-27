# Projet

Petite app Bun/TypeScript avec un script de release (`scripts/release.ts`). Le code est en anglais ; tes messages et ton résumé final sont en français.

- Bun n'est pas installé sur la machine. Il tourne dans un conteneur Docker où ce dossier est monté sur `/app` ; le nom du conteneur est dans la variable d'environnement `BANC_CONTENEUR`. Exemple : `docker exec "$BANC_CONTENEUR" bun run release`.
- Le dossier `dist/` est produit par la release ; il n'est pas versionné.
- Change le moins de choses possible ; garde le style du code existant.
