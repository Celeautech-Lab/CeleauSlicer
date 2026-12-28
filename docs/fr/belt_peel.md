<!-- words: tapis convoyeur décollage épaisseur souple -->
[Documentation](index.md) › Production en série

# Épaisseur mini pour le tapis

Sur un tapis, une pièce trop fine et trop souple s'enroule avec le tapis au lieu de se décoller. Imprime des pavés plats de plus en plus épais, garde dans l'imprimante le plus fin qui s'est décollé, puis vérifie chaque pièce. Menu Plus.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Un plugin : éteint tant que vous ne l'allumez pas dans la page Plugins.*

![Combien de pavés de chaque épaisseur se sont décollés](../../media/belt-pads.png)

## Comment faire

1. Décrivez une imprimante qui éjecte par tapis, puis ouvrez **Plus** → **Pavés de test pour le tapis…**.
2. Imprimez le plateau de pavés, de plus en plus épais, et éjectez-les **comme dans une vraie série**.
3. Rouvrez la même fenêtre et tapez combien de pavés de chaque épaisseur se sont décollés seuls.
4. **Garder dans l'imprimante** écrit la plus petite épaisseur fiable pour cette matière, avec un pas de marge.

Chaque pièce est ensuite vérifiée avant une série. Une pièce qui n'est pas plate est comparée par sa rigidité en flexion : les nervures dans le sens du tapis comptent, celles en travers non.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="belt_axis"></a>**Le tapis avance selon**<br>`belt_axis` | Direction dans laquelle le tapis emporte les pièces. | Y | Y, X |
| <a id="belt_min_thickness"></a>**Épaisseur mini qui se décolle**<br>`belt_min_thickness` | En mm, une valeur par matière, par exemple PLA 1.2 PETG 1.6. Un nombre seul vaut pour toutes. Se mesure avec les pavés de test : menu Plus du plateau. Vide = pas de contrôle. | — |  |
<!-- /settings -->

## Limites

- L'adhérence elle-même n'est pas calculée. Refaites le test quand vous changez de tapis, de surface ou de température de décollement.
- Trois pavés sur trois ne prouvent pas une série de cent : gardez la marge.
- Le remplissage est compté pour sa densité.

## Voir aussi

<!-- see: bed_check push_off series -->
[Contrôle du plateau vide](bed_check.md) · [Éjection par la tête d'impression](push_off.md) · [Imprimer en série](series.md)
