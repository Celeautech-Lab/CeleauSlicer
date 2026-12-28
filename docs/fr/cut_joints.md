<!-- words: couper plan goujon plot clip queue d'aronde connecteur -->
[Documentation](index.md) › Créer et modifier des pièces

# Découpe avec assemblage

Coupe un objet selon un plan incliné et ajoute des tenons, des goujons, des clips, des trous ou une queue d'aronde pour le remonter. Sélectionnez un objet, puis menu Plus.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Toujours présent.*

![Découpe avec des plots](../../media/cut.png)

## Comment faire

1. Sélectionnez un objet, puis ouvrez **Plus** → **Couper avec assemblage…**.
2. Réglez le plan : hauteur, inclinaison, direction. Choisissez l'assemblage : plots, goujons, clips, trous ou queue d'aronde.
3. Cliquez dans la section pour ajouter un assemblage, dessus pour l'enlever. **Les placer** le fait pour vous.

## Limites

- Le jeu dépend de votre imprimante : imprimez d'abord un petit essai.
- Le bourrelet d'un clip est limité pour que son pied ne plie que de 1,5 % au plus, d'après la formule d'une poutre. Un clip imprimé debout casse entre ses couches.

## Voir aussi

<!-- see: fit_bed try_zone models -->
[Pièces plus grandes que le plateau](fit_bed.md) · [Essayer seulement cette zone](try_zone.md) · [Modèles et plateaux](models.md)
