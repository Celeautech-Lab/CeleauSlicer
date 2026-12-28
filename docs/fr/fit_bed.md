<!-- words: trop grande couper morceaux plots coller -->
[Documentation](index.md) › Créer et modifier des pièces

# Pièces plus grandes que le plateau

Quand une pièce ne rentre pas sur le plateau, propose de la tourner, de la réduire, ou de la découper en morceaux avec des plots de centrage. Aussi dans le menu Plus.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Toujours présent.*

![Une pièce coupée en trois morceaux avec des plots](../../media/fit-bed.png)

## Comment faire

Quand une pièce ne rentre pas, une fenêtre propose de **la tourner**, **la réduire**, ou **la couper en morceaux** avec des plots qui les centrent. Aussi dans **Plus** → **Découper pour le plateau…**.

1. Choisissez le nombre de morceaux en X, Y et Z, les plots et leur jeu.
2. Chaque plan glisse là où les plots tiennent le mieux.
3. Les morceaux vont sur autant de plateaux que nécessaire. Les plots séparés sont imprimés d'abord, pour essayer l'ajustement.

## Limites

- Les morceaux doivent être collés : les plots ne font que centrer. La solidité du joint n'est pas calculée.

## Voir aussi

<!-- see: cut_joints models -->
[Découpe avec assemblage](cut_joints.md) · [Modèles et plateaux](models.md)
