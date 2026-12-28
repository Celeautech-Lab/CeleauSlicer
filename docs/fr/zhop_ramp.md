<!-- words: saut de Z pente levée déplacement -->
[Documentation](index.md) › Qualité d'impression

# Z hop en pente

La buse monte en se déplaçant au lieu de s'élever sur place : moins de gouttes, et moins de temps perdu avec un axe Z lent. Dans les réglages de rétraction de l'imprimante.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Un plugin : éteint tant que vous ne l'allumez pas dans la page Plugins.*

## Comment faire

Dans les réglages de l'imprimante, groupe **Rétraction**, choisissez une forme inclinée pour **Forme du Z hop** : la buse monte au début du déplacement, et descend tout droit à la fin.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="z_hop_type"></a>**Forme du Z hop**<br>`z_hop_type` | En pente : montée au début du déplacement, descente verticale à la fin. Vertical aussi quand le déplacement est trop court pour la vitesse de l'axe Z. | Vertical | Vertical, En pente |
<!-- /settings -->

## Limites

- Quand le déplacement est trop court pour la vitesse de l'axe Z, le saut reste droit.

## Voir aussi

<!-- see: restart_extra coast -->
[Longueur ajoutée après une rétraction](restart_extra.md) · [Arrêt anticipé en fin de ligne](coast.md)
