<!-- words: couches en briques décalées résistance entre couches -->
[Documentation](index.md) › Solidité, supports et adhérence

# Couches en briques

Une paroi intérieure sur deux est décalée d'une demi-couche vers le haut, comme des briques : les joints entre couches ne sont plus alignés. Il faut au moins deux parois. Dans les réglages des parois.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Un plugin : éteint tant que vous ne l'allumez pas dans la page Plugins.*

![Coupe des parois, sans et avec](../../media/bricks.png)

## Comment faire

Onglet **Solidité**, groupe **Parois** : allumez **Parois posées en briques**, avec deux parois au moins. Une paroi interne sur deux est décalée d'une demi-couche : les joints entre les couches ne sont plus alignés.

Imprimez deux éprouvettes, avec et sans, avant d'y compter : le [mode ingénieur](engineer.md) les fabrique.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="brick_layers"></a>**Parois posées en briques**<br>`brick_layers` | Fait pour mieux résister entre les couches : mesurez-le sur votre machine, avec et sans. Les parois sont imprimées en deux passes, un peu plus lentement. Des brevets sont discutés autour de ce motif, surtout aux États-Unis : vérifiez avant d'y vendre des pièces faites ainsi. Aussi pour un seul objet. | éteint |  |
<!-- /settings -->

## Limites

- Ce que cela apporte sur votre machine n'est pas connu : seul un essai le dit.
- Les parois sont imprimées en deux passes, un peu plus lentement.
- Des brevets sont discutés autour de ce motif dans certains pays : vérifiez avant de vendre des pièces faites ainsi.

## Voir aussi

<!-- see: engineer dense_skin -->
[Mode ingénieur](engineer.md) · [Remplissage plus dense près des surfaces](dense_skin.md)
