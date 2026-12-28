<!-- words: horaire fin découper bobine durée coût prix fiche de production -->
[Documentation](index.md) › Plusieurs impressions à la suite

# Planning et coûts

Quand chaque pièce sera finie, comment découper une longue série, et ce qu'elle coûte.

> **Testé sur l'ordinateur.** Rien à imprimer ici : vérifié par des tests automatiques.

- **Début** : quand le premier fichier démarre. Le tableau donne la fin de chaque pièce.
- **Découper la sortie** : plusieurs fichiers, chacun sous une limite de filament ou de durée : une bobine, une nuit, une équipe. Une pièce n'est jamais coupée en deux.
- **Fiche de production :** PDF ou CSV, avec les pièces, les durées et les coûts.

## Coûts

Tapez vos valeurs dans **Réglages** → **Temps et coûts** : prix du filament, machine à l'heure, puissance et prix de l'électricité, main-d'œuvre, part de ratés, marge. Un champ vide n'est pas compté, et signalé comme manquant.

## Limites

- Les durées sont des estimations : [Durées réelles](true_times.md) les corrige d'après vos propres impressions.
- Chaque fichier est supposé démarrer juste après le précédent.
- Aucune taxe n'est comprise dans le prix de vente.
