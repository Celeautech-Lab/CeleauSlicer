<!-- words: pare-vent courant d'air ABS ASA caisson -->
[Documentation](index.md) › Solidité, supports et adhérence

# Paravent

La jupe monte avec les pièces et garde l'air chaud autour : moins de décollement et de fissures en ABS ou en ASA sur une imprimante ouverte. Onglet Support.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Un plugin : éteint tant que vous ne l'allumez pas dans la page Plugins.*

## Comment faire

Onglet **Support**, groupe **Adhérence** : allumez **Paravent**. La jupe monte avec les pièces et garde l'air chaud autour d'elles.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="draft_shield"></a>**Paravent**<br>`draft_shield` | Une ligne, à la distance de la jupe. Avec un seul filament, et pas avec des objets imprimés l'un après l'autre. | éteint |  |
| <a id="draft_shield_height"></a>**Hauteur du paravent**<br>`draft_shield_height` | 0 = aussi haut que les pièces. | 0 mm | 0 – 5000 |
<!-- /settings -->

## Limites

- Il ne remplace pas un caisson pour les grandes pièces.
- Avec un seul filament, et pas avec des objets imprimés l'un après l'autre.

## Voir aussi

<!-- see: brim_ears raft -->
[Bordure aux coins seulement](brim_ears.md) · [Raft](raft.md)
