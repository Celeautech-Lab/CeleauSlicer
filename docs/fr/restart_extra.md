<!-- words: longueur supplémentaire reprise trou début de ligne -->
[Documentation](index.md) › Qualité d'impression

# Longueur ajoutée après une rétraction

Pousse un peu plus de filament qu'il n'en a été retiré, pour remplacer ce qui a coulé pendant le déplacement : lignes qui commencent par un trou, surtout avec une grosse buse. Peut être réduite après un court déplacement. Dans les réglages de rétraction de l'imprimante, avec son banc d'essai.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Un plugin : éteint tant que vous ne l'allumez pas dans la page Plugins.*

## Comment faire

1. Réglez d'abord la température, la rétraction et l'avance de pression.
2. Imprimez le banc **reprise après un déplacement** : il montre plusieurs valeurs côte à côte.
3. Dans les réglages de l'imprimante, groupe **Rétraction**, augmentez **Longueur ajoutée à la reprise** quand les lignes commencent par un trou ; baissez, même sous 0, quand elles commencent par une bosse.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="restart_extra"></a>**Longueur ajoutée à la reprise**<br>`restart_extra` | Filament ajouté à la fin d'un déplacement avec rétraction. Augmentez-la quand les lignes commencent par un trou, baissez-la (même sous 0) quand elles commencent par une goutte. Réglez d'abord la température, la rétraction et la pressure advance. | 0 mm | -50 – 50 |
| <a id="restart_extra_from"></a>**Entière à partir d'un déplacement de**<br>`restart_extra_from` | Un déplacement plus court n'en reçoit que sa part : moitié de la distance, moitié de la longueur. 0 = toujours entière. | 0 mm | 0 – 500 |
<!-- /settings -->

## Limites

- Utile surtout avec une grosse buse.

## Voir aussi

<!-- see: coast benches zhop_ramp -->
[Arrêt anticipé en fin de ligne](coast.md) · [Bancs d'essai](benches.md) · [Z hop en pente](zhop_ramp.md)
