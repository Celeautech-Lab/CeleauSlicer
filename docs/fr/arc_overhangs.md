<!-- words: arcs surplomb sans support dans le vide -->
[Documentation](index.md) › Solidité, supports et adhérence

# Surplombs en arcs, sans support

Imprime sans aucun support un surplomb plat tenu d'un seul côté : chaque fil est un arc qui s'appuie sur le précédent. Expérimental : lent, froid et ventilation à fond, et jamais encore essayé avec ce logiciel. Dans les réglages des supports.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Un plugin : éteint tant que vous ne l'allumez pas dans la page Plugins.*

## Comment faire

Onglet **Support** : allumez **Surplombs en arcs, sans support**. Chaque fil est un arc qui s'appuie sur le précédent.

Essayez d'abord sur une petite pièce, avec une matière qui aime le ventilateur, aussi froid qu'elle coule encore.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="arc_overhangs"></a>**Surplombs en arcs, sans support**<br>`arc_overhangs` | Expérimental. Seulement les surplombs plats plus larges que les parois ; ce qui est tenu aux deux bouts reste un pont. Les arcs sont imprimés avant les parois. Essayez d'abord sur une petite pièce, avec une matière qui supporte bien le ventilateur, aussi froide qu'elle coule encore. Aussi pour un seul objet. | éteint |  |
| <a id="arc_speed"></a>**Vitesse des arcs**<br>`arc_speed` | 5 mm/s est la valeur utilisée par l'auteur de la méthode avec du PLA. Moins vite si les arcs s'affaissent. Aussi pour un seul objet. | 5 mm/s | 0.5 – 100 |
| <a id="arc_spacing"></a>**Écart entre les arcs**<br>`arc_spacing` | En pourcentage du diamètre de buse : sous 100, chaque fil appuie contre le précédent. Aussi pour un seul objet. | 90 % | 40 – 120 |
| <a id="arc_reach"></a>**Plus longue portée des arcs**<br>`arc_reach` | Plus loin du bord soutenu, les supports habituels sont utilisés s'ils sont activés. 0 = sans limite. Aussi pour un seul objet. | 0 mm | 0 – 1000 |
<!-- /settings -->

## Limites

- Seulement les surplombs plats, tenus d'un côté et plus larges que les parois. Ce qui est tenu des deux côtés reste un pont.
- Lent : 5 mm/s est la vitesse publiée par l'auteur de la méthode, pour du PLA.

## Voir aussi

<!-- see: bare_bridges overhang_steps -->
[Pas de support sous les ponts](bare_bridges.md) · [Ralentissement progressif des surplombs](overhang_steps.md)
