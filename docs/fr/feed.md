<!-- words: granulés vis 2,85 mm extrudeuse diamètre -->
[Documentation](index.md) › Imprimantes et usage courant

# Autres diamètres de filament et têtes à granulés

Filament de 1,75 mm, de 2,85 mm ou de tout autre diamètre, ou vis alimentée en granulés, dont le débit se compte en mm³ par unité de E. Dans les réglages de l'imprimante, avec un étalonnage par pesée.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Toujours présent.*

## Comment faire

1. Dans les réglages de l'imprimante, groupe **Alimentation**, choisissez ce que prend la tête : un filament et son diamètre, ou des granulés.
2. Pour une vis, gardez 2,405 mm³ par unité de E si votre firmware est réglé comme pour un filament de 1,75 mm, ou 1 s'il compte en mm³.
3. **Plus** → **Peser ce que pousse la tête…** écrit un fichier d'essai et corrige la valeur d'après le poids de ce qui est sorti. Pour un filament d'un autre diamètre, il donne la correction de `rotation_distance`, ou des pas par mm.
4. Augmentez la limite de débit de la matière à ce que votre tête fait fondre, sinon l'impression prend des jours.

**Klipper, section `[extruder]` :** `filament_diameter` doit être la valeur donnée dans l'aperçu. Avec beaucoup de E par mm de ligne, regardez aussi `instantaneous_corner_velocity` (1 mm/s quand il n'est pas écrit), qui ralentit la tête entre des lignes de largeurs différentes, et `max_extrude_only_distance` (50 mm), qui limite les rétractions et les purges.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="feed"></a>**La tête prend**<br>`feed` | Une vis se compte en mm³ par unité de E. | Filament | Filament, Des granulés, poussés par une vis |
| <a id="feed_diameter"></a>**Diamètre du filament**<br>`feed_diameter` | Taille pour laquelle la tête est faite : 1,75, 2,85… Un filament garde son propre diamètre mesuré s'il en est à moins de 10 % ; sinon celui-ci est utilisé. 0 = toujours celui du filament. | 0 mm | 0 – 20 |
| <a id="feed_volume"></a>**Matière par unité de E**<br>`feed_volume` | Granulés seulement : ce que la vis pousse quand on demande 1 mm au firmware. À mesurer avec « Peser ce que pousse la tête… ». 2,405 = comme un filament de 1,75 mm. 1 = le firmware compte en mm³. | 2.405 mm³ | 0.01 – 1000 |
<!-- /settings -->

## Limites

- Buses jusqu'à 25 mm. Quand on décrit une imprimante, un profil d'impression adapté à sa buse est choisi.
- Une vis dont le débit ne suit pas la vitesse n'est pas gérée : il faut d'abord mesurer sa vraie courbe.
- Un filament garde son propre diamètre mesuré s'il est à moins de 10 % de celui de la tête.

## Voir aussi

<!-- see: printer coast restart_extra weigh_parts -->
[Décrire son imprimante](printer.md) · [Arrêt anticipé en fin de ligne](coast.md) · [Longueur ajoutée après une rétraction](restart_extra.md) · [Peser les pièces](weigh_parts.md)
