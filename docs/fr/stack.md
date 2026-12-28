<!-- words: empiler tour lot pièces plates -->
[Documentation](index.md) › Production en série

# Copies empilées

Imprime des pièces plates les unes sur les autres, avec une couche vide entre elles, à séparer ensuite : tout un lot sans éjection. Le dessous est plus rugueux que sur le plateau. Menu Plus.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Un plugin : éteint tant que vous ne l'allumez pas dans la page Plugins.*

## Comment faire

1. Gardez une pièce plate sur le plateau, puis ouvrez **Plus** → **Empiler des copies…**.
2. Choisissez le nombre de copies et de couches vides entre elles. Une couche est le départ habituel.
3. **Essayez d'abord avec deux copies :** leur séparation dépend de la matière, de la hauteur de couche et du ventilateur.

## Limites

- Le dessous doit reposer à plat sur le dessus de la copie d'en dessous : une pièce qui pendrait est refusée, avec la part qui pend.
- Éteignez d'abord les couches adaptatives.
- Le dessous est plus rugueux que sur le plateau.

## Voir aussi

<!-- see: nest one_by_one -->
[Rangement serré](nest.md) · [Objets l'un après l'autre](one_by_one.md)
