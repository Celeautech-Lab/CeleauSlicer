<!-- words: tour vacille plateau mobile vibration -->
[Documentation](index.md) › Qualité d'impression

# Ralentir quand la pièce monte

Au-dessus d'une hauteur choisie, vitesses et accélérations baissent peu à peu. Pour les tours et les pièces fines sur un plateau mobile. Dans les réglages de vitesse.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Un plugin : éteint tant que vous ne l'allumez pas dans la page Plugins.*

## Comment faire

Onglet **Vitesse**, groupe **Pièces hautes** : choisissez la hauteur où le ralentissement commence, celle où il est complet, et la part de la vitesse gardée à cet endroit.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="tall_from"></a>**Ralentir à partir de**<br>`tall_from` | 0 = jamais. Vitesses et accélérations baissent à partir de cette hauteur. | 0 mm | 0 – 5000 |
| <a id="tall_full"></a>**Au plus lent à**<br>`tall_full` | Hauteur où la vitesse la plus basse est atteinte. | 250 mm | 0 – 5000 |
| <a id="tall_percent"></a>**Vitesse la plus basse**<br>`tall_percent` | Part des vitesses et accélérations normales gardée à cette hauteur. | 50 % | 5 – 100 |
<!-- /settings -->

## Limites

- Tout le plateau ralentit, pas un seul objet : voir [Réglages par hauteur](height_ranges.md) pour un seul.

## Voir aussi

<!-- see: height_ranges print_check -->
[Réglages par hauteur](height_ranges.md) · [Contrôle avant impression](print_check.md)
