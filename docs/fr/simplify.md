<!-- words: décimer triangles scan STL lourd -->
[Documentation](index.md) › Créer et modifier des pièces

# Simplification du maillage

Enlève les triangles qui ne changent rien à l'échelle d'une impression : les scans et les STL très fins se tranchent plus vite et font des projets plus légers. Sélectionnez un objet, puis menu Plus.

> **Testé sur l'ordinateur.** Rien à imprimer ici : vérifié par des tests automatiques.

*Un plugin : éteint tant que vous ne l'allumez pas dans la page Plugins.*

## Comment faire

1. Sélectionnez un objet, puis ouvrez **Plus** → **Simplifier le maillage…**.
2. Choisissez le plus grand écart avec le modèle. En dessous de 0,01 mm, rien n'est perdu : une imprimante est rarement plus précise.

## Limites

- La peinture de l'objet (supports, couture, couleurs) n'est pas gardée.

## Voir aussi

<!-- see: models -->
[Modèles et plateaux](models.md)
