<!-- words: radeau plateau pas plat adhérence -->
[Documentation](index.md) › Solidité, supports et adhérence

# Raft

Imprime quelques couches larges sous les pièces et leurs supports, à décoller ensuite : pour un plateau pas plan, un petit pied ou une matière qui se soulève. Coûte du temps et de la matière, et le dessous est moins lisse. Dans les réglages d'adhérence.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Toujours présent.*

## Comment faire

Onglet **Support**, groupe **Adhérence** : donnez un nombre de **Couches de raft**. 3 convient presque toujours. Pour un plateau pas plat, un petit pied, ou une matière qui se décolle.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="raft_layers"></a>**Couches de raft**<br>`raft_layers` | 0 = pas de raft. La dernière est pleine, les autres sont ajourées. 3 convient dans la plupart des cas. | 0 | 0 – 20 |
| <a id="raft_expansion"></a>**Raft autour de la pièce**<br>`raft_expansion` | De combien le radeau dépasse de la pièce. Plus grand : tient mieux, coûte plus. | 3 mm | 0 – 50 |
| <a id="raft_gap"></a>**Jeu au-dessus du raft**<br>`raft_gap` | Vide laissé entre le raft et la pièce. Plus grand : se décolle mieux, avec un dessous plus rugueux. | 0.2 mm | 0 – 5 |
<!-- /settings -->

## Limites

- Il coûte du temps et de la matière, et le dessous de la pièce est moins lisse.
- Si le radeau ne se détache pas, augmentez l'espace au-dessus de lui.

## Voir aussi

<!-- see: brim_ears draft_shield -->
[Bordure aux coins seulement](brim_ears.md) · [Paravent](draft_shield.md)
