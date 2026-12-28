<!-- words: arrêt anticipé suintement granulés vis pression -->
[Documentation](index.md) › Qualité d'impression

# Arrêt anticipé en fin de ligne

Arrête l'extrudeur un peu avant la fin d'une ligne quand la tête part ensuite ailleurs : la pression restée dans la buse finit la ligne au lieu de couler pendant le déplacement. Pour les têtes à granulés, qui ne peuvent pas vraiment rétracter, et les grosses buses. Dans les réglages de rétraction de l'imprimante, avec son banc d'essai.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Un plugin : éteint tant que vous ne l'allumez pas dans la page Plugins.*

## Comment faire

1. Imprimez le banc **arrêt anticipé en fin de ligne**.
2. Dans les réglages de l'imprimante, groupe **Rétraction**, donnez à **Arrêter de pousser avant la fin** le volume du meilleur carreau.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="coast_volume"></a>**Arrêter de pousser avant la fin**<br>`coast_volume` | Volume laissé à la pression à la fin d'une ligne, avant un déplacement hors de la pièce. Jamais plus d'un quart de la ligne. Trop laisse un trou en fin de ligne. 0 = aucun. Souvent inutile avec la pressure advance. | 0 mm³ | 0 – 5000 |
<!-- /settings -->

## Limites

- Jamais plus d'un quart de la ligne. Trop laisse un trou en fin de ligne.
- Souvent inutile avec l'avance de pression.

## Voir aussi

<!-- see: feed restart_extra benches -->
[Autres diamètres de filament et têtes à granulés](feed.md) · [Longueur ajoutée après une rétraction](restart_extra.md) · [Bancs d'essai](benches.md)
