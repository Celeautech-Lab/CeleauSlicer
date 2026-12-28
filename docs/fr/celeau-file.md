<!-- words: projet enregistrer ouvrir archive format récupération -->
[Documentation](index.md) › Plusieurs impressions à la suite

# Le fichier .celeau

Un seul fichier contient toute la série, et la rouvre exactement comme elle était.

> **Testé sur l'ordinateur.** Rien à imprimer ici : vérifié par des tests automatiques.

Il garde les modèles, les copies, les places, les réglages des trois niveaux, les profils, l'ordre, les quantités, les cycles, la transition et le G-code tranché. Il s'ouvre aussi sur un autre ordinateur.

C'est une archive ZIP : `project.json`, `meshes/`, `gcode/`. Il ne contient ni chemin de votre ordinateur, ni adresse, ni clé.

- `Ctrl+S` enregistre, `Ctrl+O` ouvre. Un double-clic sur le fichier l'ouvre aussi, avec l'installateur Windows.
- La série ouverte est aussi gardée toutes les deux minutes : après un plantage, elle est proposée au démarrage suivant.

## Limites

- Il contient vos modèles : ne le partagez que si vous avez le droit de les partager.
- Une série faite avec un plugin absent le dit. Si vous l'enregistrez, les réglages de ce plugin sont perdus.
- Un fichier fait par une version plus récente est refusé.
