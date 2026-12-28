<!-- words: remplissage graduel densité variable peau -->
[Documentation](index.md) › Solidité, supports et adhérence

# Remplissage plus dense près des surfaces

Un remplissage léger au milieu, plus dense le long des parois ou sous les faces supérieures : une pièce fléchie travaille surtout près de sa peau, et un toit a besoin d'appuis juste dessous. Dans les réglages de remplissage.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Un plugin : éteint tant que vous ne l'allumez pas dans la page Plugins.*

## Comment faire

Onglet **Solidité**, groupe **Remplissage plus dense près des surfaces** : donnez une largeur le long des parois, une hauteur sous les surfaces du dessus, ou les deux, puis la densité à cet endroit.

Une pièce qui plie travaille surtout près de sa peau, et un toit a besoin d'appui juste dessous.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="dense_walls"></a>**Le long des parois, sur**<br>`dense_walls` | Largeur de la bande plus dense. 0 = aucune. Aussi pour un seul objet. | 0 mm | 0 – 500 |
| <a id="dense_top"></a>**Sous les faces supérieures, sur**<br>`dense_top` | Hauteur de la zone plus dense. 0 = aucune. Aussi pour un seul objet. | 0 mm | 0 – 500 |
| <a id="dense_density"></a>**Densité à cet endroit**<br>`dense_density` | Le double ou le triple de la densité normale garde les lignes alignées, sauf avec le gyroïde. Aussi pour un seul objet. | 30 % | 1 – 100 |
<!-- /settings -->

## Limites

- Deux ou trois fois la densité normale garde les lignes alignées, sauf avec le gyroïde.

## Voir aussi

<!-- see: tree_infill thick_infill brick -->
[Remplissage seulement sous les plafonds](tree_infill.md) · [Remplissage toutes les deux couches ou plus](thick_infill.md) · [Couches en briques](brick.md)
