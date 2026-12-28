<!-- words: mélange de couleurs alterner -->
[Documentation](index.md) › Qualité d'impression

# Couches de deux couleurs en alternance

Alterne les couches de deux filaments dans un objet : de loin, l'œil voit une couleur entre les deux. Dans les réglages des filaments.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Un plugin : éteint tant que vous ne l'allumez pas dans la page Plugins.*

## Comment faire

1. Ajoutez un second filament.
2. Dans les réglages des filaments, choisissez celui qui alterne avec celui de l'objet, et combien de couches chacun imprime.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="mix_filament"></a>**Alterner avec**<br>`mix_filament` | Numéro du filament qui alterne avec celui de l'objet. 0 = aucun. Un changement de filament par tour : la purge et la durée augmentent beaucoup, regardez-les avant d'imprimer. Aussi pour un seul objet. | 0 | 0 – 16 |
| <a id="mix_own_layers"></a>**Couches du filament de l'objet**<br>`mix_own_layers` | Avant que l'autre filament prenne son tour. Aussi pour un seul objet. | 1 | 1 – 100 |
| <a id="mix_other_layers"></a>**Couches de l'autre**<br>`mix_other_layers` | Avant que le filament de l'objet revienne. Aussi pour un seul objet. | 1 | 1 – 100 |
<!-- /settings -->

## Limites

- Un changement de filament par tour : la purge et la durée augmentent beaucoup. Regardez-les dans l'aperçu avant d'imprimer.

## Voir aussi

<!-- see: filaments interlock -->
[Plusieurs filaments dans une pièce](filaments.md) · [Imbrication de deux matières](interlock.md)
