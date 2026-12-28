<!-- words: imbrication calepinage plus de pièces par plateau contour -->
[Documentation](index.md) › Production en série

# Rangement serré

Emboîte les pièces dans les creux les unes des autres et les tourne, d'après leur vrai contour et non un rectangle : plus de pièces par plateau. Remplit aussi le plateau de copies, et sert à la recherche de la quantité la plus rapide. Menu Plus.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Un plugin : éteint tant que vous ne l'allumez pas dans la page Plugins.*

![Rangement serré : 9 puis 26 pièces en L, 9 puis 18 pièces en C sur le même plateau, à 3 mm](../../media/nest.png)

## Comment faire

1. Mettez les pièces sur le plateau, puis ouvrez **Plus** → **Rangement serré…**.
2. Choisissez la distance entre les pièces, et si le plateau doit être rempli de copies.

Il sert aussi à la recherche de la quantité la plus rapide, dans le menu des plateaux.

## Limites

- Pour remplir le plateau, gardez une seule pièce dessus.
- Un plateau avec des volumes (négatif, zone de remplissage…) est rangé sans tourner les pièces, et n'est pas rempli.
- Une pièce dans le creux d'une autre est plus difficile à retirer à la main.

## Voir aussi

<!-- see: stack bed_wear series -->
[Copies empilées](stack.md) · [Usure du plateau](bed_wear.md) · [Imprimer en série](series.md)
