<!-- words: combiner remplissage couches plus rapide -->
[Documentation](index.md) › Solidité, supports et adhérence

# Remplissage toutes les deux couches ou plus

Couches fines pour les parois, épaisses pour le remplissage : il est imprimé une fois pour deux couches ou plus, avec autant de plastique. Fait gagner du temps avec des couches fines ou une grosse buse. Dans les réglages de remplissage.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Un plugin : éteint tant que vous ne l'allumez pas dans la page Plugins.*

## Comment faire

Onglet **Solidité**, groupe **Remplissage** : choisissez combien de couches de paroi vont avec une couche de remplissage. Le remplissage est alors imprimé une fois, plus épais, avec autant de plastique.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="infill_every"></a>**Imprimé toutes les**<br>`infill_every` | 2 : le remplissage de deux couches en un passage, deux fois plus épais. Parois, dessus et dessous gardent leurs couches. Aussi pour un seul objet. | 1 couches | 1 – 10 |
| <a id="infill_thickest"></a>**Ligne de remplissage la plus épaisse**<br>`infill_thickest` | Au-dessus de 80 %, une ligne est à peine écrasée sur celle du dessous et tient moins bien. Le nombre de couches est réduit pour rester en dessous. Aussi pour un seul objet. | 80 % de la buse | 30 – 100 |
<!-- /settings -->

## Limites

- Au-delà de 80 % de la buse, une ligne épaisse tient moins bien sur celle du dessous : le nombre de couches est réduit pour rester en dessous.

## Voir aussi

<!-- see: dense_skin tree_infill what_if -->
[Remplissage plus dense près des surfaces](dense_skin.md) · [Remplissage seulement sous les plafonds](tree_infill.md) · [Gagner du temps et de la matière](what_if.md)
