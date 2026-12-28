<!-- words: imbrication deux matières TPU PLA barres -->
[Documentation](index.md) › Solidité, supports et adhérence

# Imbrication de deux matières

Deux matières qui ne collent pas ensemble tiennent par leur forme : autour de leur frontière, des barres de l'une croisent des barres de l'autre, dans la pièce. Dans les réglages des filaments, avec plusieurs filaments.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Un plugin : éteint tant que vous ne l'allumez pas dans la page Plugins.*

## Comment faire

Avec plusieurs filaments, dans les réglages des filaments : allumez **Imbriquer les matières**. Autour de la frontière, des barres d'une matière croisent des barres de l'autre, à l'intérieur de la pièce. Rien ne se voit dehors.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="interlock"></a>**Imbriquer les matières**<br>`interlock` | Pour deux filaments qui ne se soudent pas, TPU et PLA par exemple. Rien n'est visible : les parois, le dessus et le dessous restent tels quels, donc une pièce plus fine que ses parois n'en a pas. Chaque couche proche de la frontière demande alors les deux filaments. Aussi pour un seul objet. | éteint |  |
| <a id="interlock_width"></a>**Largeur des barres**<br>`interlock_width` | Leur hauteur aussi. Deux lignes au moins. Aussi pour un seul objet. | 0.8 mm | 0.2 – 50 |
| <a id="interlock_depth"></a>**Profondeur de chaque côté de la frontière**<br>`interlock_depth` | Deux fois la largeur au moins, pour que les barres se croisent. Aussi pour un seul objet. | 1.6 mm | 0.2 – 100 |
<!-- /settings -->

## Limites

- Une pièce plus fine que ses parois n'en reçoit pas.
- Chaque couche proche de la frontière demande les deux filaments : plus de changements, plus de purge.

## Voir aussi

<!-- see: filaments mix_filaments -->
[Plusieurs filaments dans une pièce](filaments.md) · [Couches de deux couleurs en alternance](mix_filaments.md)
