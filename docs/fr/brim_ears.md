<!-- words: oreilles de souris coins décollement adhérence -->
[Documentation](index.md) › Solidité, supports et adhérence

# Bordure aux coins seulement

Une pièce se décolle par ses coins : un disque sur chacun tient presque aussi bien qu'une bordure entière, et se nettoie plus vite. Donnez une largeur de bordure, puis activez-le (onglet Support).

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Toujours présent.*

## Comment faire

Onglet **Support**, groupe **Adhérence** : donnez une largeur de bordure, puis allumez **Bordure aux coins seulement**. Des disques tiennent les angles vifs, là où une pièce se décolle d'abord, et il y a moins à découper ensuite.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="brim_ears"></a>**Bordure aux coins seulement**<br>`brim_ears` | La largeur de bordure est le rayon des disques. Une pièce ronde n'a pas de coin, donc pas de bordure. Aussi pour un seul objet. | éteint |  |
| <a id="brim_ears_angle"></a>**Coins plus fermés que**<br>`brim_ears_angle` | Seuls les angles plus vifs que cela reçoivent un disque. Aussi pour un seul objet. | 125 ° | 20 – 175 |
<!-- /settings -->

## Limites

- Une pièce ronde n'a pas d'angle, donc pas de bordure.

## Voir aussi

<!-- see: raft draft_shield -->
[Raft](raft.md) · [Paravent](draft_shield.md)
