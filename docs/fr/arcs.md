<!-- words: arcs G2 G3 taille du fichier -->
[Documentation](index.md) › Imprimantes et usage courant

# Arcs dans le G-code (G2, G3)

Écrit les courbes sous forme d'arcs : un fichier bien plus petit, qu'une liaison lente ou une vieille carte suit sans s'arrêter. Inutile avec Klipper, qui les redécoupe. Dans les réglages de G-code de l'imprimante.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Toujours présent.*

## Comment faire

Dans les réglages de l'imprimante, groupe **G-code** : allumez **Écrire des arcs (G2, G3)**. Le fichier devient beaucoup plus petit, ce qui aide une liaison lente ou une vieille carte.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="arc_fitting"></a>**Écrire des arcs (G2, G3)**<br>`arc_fitting` | Votre firmware doit les connaître : ARC_SUPPORT pour Marlin, une section [gcode_arcs] pour Klipper. Klipper les découpe en morceaux de 1 mm quand « resolution » n'y est pas écrit : plus grossier que sans arcs. Pas utilisé en vase spirale. | éteint |  |
| <a id="arc_tolerance"></a>**Écart au tracé réel**<br>`arc_tolerance` | Plus grand écart entre un arc et les lignes qu'il remplace. | 0.02 mm | 0.002 – 0.5 |
<!-- /settings -->

## Limites

- Votre firmware doit les connaître : `ARC_SUPPORT` pour Marlin, une section `[gcode_arcs]` pour Klipper.
- Inutile avec Klipper, qui les recoupe.
- Pas utilisé sur un vase en spirale.

## Voir aussi

<!-- see: printer binary_gcode -->
[Décrire son imprimante](printer.md) · [G-code binaire (.bgcode)](binary_gcode.md)
