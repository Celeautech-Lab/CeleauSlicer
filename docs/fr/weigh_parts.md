<!-- words: balance poids masse débit dérive sous-extrusion -->
[Documentation](index.md) › Production en série

# Peser les pièces

Compare la masse des pièces imprimées avec celle prévue : corrige le débit, et montre une dérive ou une pièce ratée dans une série. Menu Plus.

> **Pas testé avec des pièces imprimées.** Le calcul est vérifié par des tests automatiques. Aucune pièce imprimée n'a été mesurée.

*Un plugin : éteint tant que vous ne l'allumez pas dans la page Plugins.*

## Comment faire

1. Imprimez une ou plusieurs pièces du plateau, puis ouvrez **Plus** → **Peser les pièces…**.
2. Tapez les masses en grammes, dans l'ordre d'impression.
3. Une pièce donne le rapport de débit ; plusieurs montrent une dérive au fil de la série, ou la pièce qui sort du lot.

## Avec une balance sur l'imprimante

Quand le plugin [Balances](scales.md) est connecté, **Lire la balance** remplit les masses de la dernière série.

## Limites

- La densité du filament doit être juste : 1 % d'erreur sur elle, c'est 1 % sur le débit.
- Pesez des pièces pleines de 20 g ou plus, sur une balance à 0,01 g.

## Voir aussi

<!-- see: shrinkage benches series -->
[Retrait de la matière](shrinkage.md) · [Bancs d'essai](benches.md) · [Imprimer en série](series.md)
