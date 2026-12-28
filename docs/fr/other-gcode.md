<!-- words: balise dossier importer -->
[Documentation](index.md) › Plusieurs impressions à la suite

# G-code d'autres slicers

Enchaîner des fichiers faits ailleurs : PrusaSlicer, OrcaSlicer, Bambu Studio, Cura.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

1. **Importer du G-code** ajoute un dossier : chaque fichier devient un plateau de la série.
2. Chaque fichier a besoin d'une ligne `; BODYSTART` avant la pièce, et d'une ligne `; BODYEND` après. L'application peut proposer où, et les écrire dans des copies placées dans `tagged/`.
3. La façon la plus sûre : ajouter une fois les deux lignes dans le profil d'imprimante de votre slicer. **Réglages** → **G-code d'autres slicers** dit où, et les copie.

Un `serie.csv` dans le dossier donne l'ordre, les quantités et les cycles.

## Limites

- Leurs vitesses, températures et mouvements ne sont pas vérifiés comme ceux des pièces tranchées ici.
- Tous les fichiers doivent être faits pour la même machine.
