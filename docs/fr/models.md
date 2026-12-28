<!-- words: importer déplacer tourner échelle miroir couper ranger -->
[Documentation](index.md) › Préparer un plateau

# Modèles et plateaux

Ajouter, placer, tourner, dimensionner, copier et couper les pièces.

> **Testé sur l'ordinateur.** Rien à imprimer ici : vérifié par des tests automatiques.

## Ajouter

**Ajouter des modèles** (`Ctrl+I`), ou déposez les fichiers sur la fenêtre : STL, OBJ, 3MF (géométrie et couleurs standard), STEP. Un maillage abîmé est réparé pendant le tranchage, et c'est dit : regardez l'aperçu.

Pour un fichier STEP ou 3MF avec plusieurs solides, le logiciel demande si c'est une seule pièce ou plusieurs objets.

## Placer

- Déplacez une pièce sur le plateau, ou tapez sa position, sa rotation, sa taille et son échelle dans l'onglet **Objet**.
- **Poser sur une face** (`F`) : cliquez sur la face qui va sur le plateau. **Orienter automatiquement** cherche le côté qui laisse le moins dans le vide.
- **Ranger** (`A`) place tout. Quand le plateau est plein, le reste va sur de nouveaux plateaux.
- **Les copies** partagent les réglages de leur objet.

## Modifier

- Clic droit : miroir, couper à une hauteur, séparer en objets, assembler en une pièce, exporter en STL.
- Pour couper en biais avec des plots ou des clips : [Découpe avec assemblage](cut_joints.md). Pour une pièce qui ne rentre pas : [Pièces plus grandes que le plateau](fit_bed.md).

## Plateaux

Chaque plateau est une impression. `+` en ajoute un ; la flèche à côté renomme, duplique ou supprime le plateau courant, et cherche la [façon la plus rapide de faire une quantité](series.md).

## Limites

- Ce qui sort du plateau, chevauche une autre pièce, ou dépasse la hauteur d'éjection est dit **avant** le tranchage.
- Un modèle dessiné en pouces sort 25,4 fois trop petit : mettez l'échelle à 2540 %.

## Voir aussi

[Pinceau et volumes](brush.md) · [Mesurer](measure.md) · [Simplification du maillage](simplify.md)
