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
- **Tournez-la à la souris.** Trois anneaux entourent la pièce sélectionnée : bleu autour de la hauteur, rouge de gauche à droite, vert d'avant en arrière. Ce sont les directions du plateau, quoi qui ait été tourné avant. L'angle avance degré par degré et accroche tous les 45° ; `Maj` le libère. Ce qui devient trop penché pour s'imprimer sans support devient orange pendant que vous tournez.
- **Changez sa taille à la souris.** Tirez un carré à un coin du dessus : les proportions restent, et le plus long côté avance millimètre par millimètre (`Maj` : n'importe quelle taille).
- Rien ne change avant que le bouton soit relâché ; `Échap` abandonne, `Ctrl+Z` revient en arrière.

![Une pièce et ses anneaux](../../media/rings.png)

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
