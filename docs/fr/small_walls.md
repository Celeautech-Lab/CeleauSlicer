<!-- words: petits périmètres vitesse trous ronds -->
[Documentation](index.md) › Qualité d'impression

# Petits contours plus lents

Sur un petit cercle, le plastique est tiré vers l'intérieur et n'a pas le temps de refroidir : les trous sortent trop petits et ovales. Ralentit les parois des trous et des pions sous un rayon que vous choisissez. Onglet Vitesse.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Toujours présent.*

## Comment faire

Onglet **Vitesse** : baissez **Petits contours** (50 % est un bon départ), et choisissez jusqu'à quel rayon cela s'applique. Les parois des petits trous et des petits pions sont alors imprimées plus lentement.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="small_speed"></a>**Petits contours**<br>`small_speed` | Part de la vitesse des parois gardée sur les petits contours. 100 = pas ralenti ; 50 est un bon départ. Aussi pour un seul objet. | 100 % | 5 – 100 |
| <a id="small_radius"></a>**Petits contours jusqu'à un rayon de**<br>`small_radius` | Les trous et les pions sous ce rayon sont imprimés plus lentement. Aussi pour un seul objet. | 6.5 mm | 0 – 100 |
<!-- /settings -->

## Limites

- Cela prend un peu de temps sur les pièces avec beaucoup de trous.
- Pour le diamètre lui-même, voir [Trous à la cote](holes.md).

## Voir aussi

<!-- see: holes overhang_steps -->
[Trous à la cote](holes.md) · [Ralentissement progressif des surplombs](overhang_steps.md)
