<!-- words: couches trajectoires vitesse débit temps pause -->
[Documentation](index.md) › Préparer un plateau

# Aperçu

Ce que l'imprimante va vraiment faire, couche par couche.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

![Aperçu](../../media/preview.png)

- **Couleur selon :** type de ligne, vitesse, débit volumique, durée de couche, ventilateur, largeur de ligne, hauteur de couche, filament.
- **Deux curseurs :** les couches à droite, les mouvements dans la couche en bas. Les flèches et `Page préc.`, `Page suiv.` parcourent les couches.
- **Pause ici :** une pause, un changement de filament ou votre propre G-code avant une couche, ou au milieu.
- **En dessous :** hauteur, contact avec le plateau, température de décollement, coût, puis ce qui peut rater, avec sa hauteur.

## Ce qu'il faut regarder

1. La première couche : tout est-il sur le plateau ?
2. Des lignes qui commencent dans le vide.
3. Des déplacements au-dessus de ce qui est déjà haut.
4. La durée de couche des pointes fines : sous quelques secondes, le plastique n'a pas le temps de refroidir.

## Limites

- La durée est calculée avec les vitesses et accélérations de votre profil. Le firmware peut faire autrement : [Durées réelles](true_times.md) la corrige d'après vos propres impressions.
- Il ne montre pas ce que font le G-code de début et de fin de votre imprimante.
