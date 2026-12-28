<!-- words: machine plateau firmware gcode de début de fin nouvelle imprimante -->
[Documentation](index.md) › Imprimantes

# Décrire son imprimante

Aucune machine n'est préréglée. La vôtre se lit dans un fichier fait pour elle, ou se tape.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

## Lire un fichier fait pour elle (le mieux)

1. Tranchez n'importe quoi avec le slicer que vous utilisez déjà pour cette imprimante : Bambu Studio, OrcaSlicer, Creality Print ou PrusaSlicer.
2. Ouvrez le G-code, le `.gcode.3mf` ou le projet 3MF dans la fenêtre **Votre imprimante**.

Les dimensions, la buse, la rétraction et les G-codes de début, de fin, de couche et de changement de filament viennent de *votre* fichier. Leurs macros `{if …}` marchent ici. Si elles demandent une valeur inconnue, le tranchage s'arrête et la nomme.

## Taper les valeurs

Nom, firmware, extrudeur, taille du plateau, hauteur, buse, et ce que prend la tête : filament de 1,75 mm, 2,85 mm ou d'un autre diamètre, ou granulés. **Lisez le G-code de début et de fin proposé** avant la première impression.

## Firmware

Klipper, Marlin, RepRapFirmware (Duet), Smoothieware, Repetier.

## Machines particulières

- Deltas et imprimantes dont le 0, 0 est au milieu du plateau (FlashForge) : [Plateaux ronds et autres origines](bed_shape.md).
- Buses jusqu'à 25 mm, autres diamètres, têtes à granulés : [Autres diamètres de filament et têtes à granulés](feed.md).
- Imprimantes qui retirent leurs pièces : [Réglages d'éjection](settings-ejection.md).

## Voir aussi

[Tous les réglages de l'imprimante](settings-printer.md) · [Connecter une imprimante](connect.md)
