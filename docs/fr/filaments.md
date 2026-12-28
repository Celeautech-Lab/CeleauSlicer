<!-- words: multicolore multimatériau AMS changeur d'outils tour de purge couleur -->
[Documentation](index.md) › Préparer un plateau

# Plusieurs filaments dans une pièce

Pour les changeurs de type AMS, les changeurs d'outils, ou les changements à la main.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

![Plusieurs filaments](../../media/multicolor.png)

1. Appuyez sur **Ajouter un filament**, jusqu'à 16. Chacun a ses réglages de matière et sa couleur.
2. Donnez-les : à un objet, à chaque corps d'une pièce (STEP ou 3MF avec plusieurs solides, ou objets assemblés en un), à une zone peinte (pinceau, face entière, bande de hauteur), ou à une fonction (parois, remplissage, supports, interface des supports). Les couleurs standard des fichiers 3MF et OBJ sont lues.
3. Dans les réglages de l'imprimante, choisissez comment votre machine change de filament, et lisez les lignes à ajouter au G-code de début.
4. **Changements…** montre le volume de purge de chaque paire. Ils sont *estimés* d'après les couleurs et les matières : baissez-les d'après vos essais.
5. Tranchez, puis lisez dans l'aperçu le nombre de changements, les grammes de chaque filament, et la part de purge.

L'ordre des filaments est choisi pour faire le moins de changements possible. La purge va sur une tour, en partie dans le remplissage ou les supports si vous le demandez, ou dans la machine.

| Changeur | Écrit par le slicer | Source |
| --- | --- | --- |
| Firmware ou macros avec `T0`, `T1`… | commande `T`, purge sur la tour | — |
| Happy Hare | `T`, plus des lignes `MMU_START_SETUP` à ajouter à votre G-code de début | [Slicer setup](https://github.com/moggieuk/Happy-Hare/wiki/Slicer-Setup) |
| AFC (Box Turtle…) | `T`, avec `PURGE_LENGTH` pour sa macro de purge | [Slicer config](https://www.armoredturtle.xyz/docs/initial-startup/09-slicer-config.html) |
| Creality CFS | `T`, purge par le firmware | [T command](https://wiki.creality.com/en/software/6-0/t-command) |
| Changeur d'outils, IDEX | préchauffe, puis `T` ; seulement un petit amorçage | [StealthChanger](https://sdylewski.github.io/StealthChanger/SoftwareAndConfig/Slicers) |
| À la main | pause et message | — |
| Bambu Lab X1 / P1 avec AMS | séquence publiée par des utilisateurs ; G-code de début et envoi non fournis | [forum](https://forum.bambulab.com/t/bambu-x1-and-p1-minimal-toolchange-g-code/46511) |

Le G-code de changement est modifiable.

## Limites

- **Commencez par une petite pièce de deux couleurs**, après avoir lu le G-code.
- Changer de couleur à chaque couche purge souvent plus de plastique que la pièce n'en contient.
- Pas pris en charge : les changeurs qui demandent au slicer de former la pointe du filament (Prusa MMU2 / MMU3). Pas vérifiés : QIDI Box, Anycubic ACE, Elegoo Canvas, FlashForge IFS.
- Dans une série, la tour de purge doit elle aussi quitter le plateau.

## Voir aussi

[Réglages](settings-multi.md) · [Couches de deux couleurs en alternance](mix_filaments.md) · [Imbrication de deux matières](interlock.md)
