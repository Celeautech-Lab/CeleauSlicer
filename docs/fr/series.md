<!-- words: série lot cycles quantité numéro refaire coût production -->
[Documentation](index.md) › Plusieurs impressions à la suite

# Imprimer en série

Une liste de plateaux imprimés l'un après l'autre avec un seul G-code, et quelque chose qui retire les pièces entre les deux.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

![La page Série](../../media/series.png)

1. Allumez-la : **Réglages** → **Production en série**, ou en décrivant une imprimante qui retire ses pièces toute seule. Trois pages apparaissent : **Série**, **Planning**, **Transition**.
2. **Préparer** : chaque plateau est un corps de la série, avec sa quantité.
3. **Transition** : le G-code entre les pièces. Celui par défaut est un exemple : une série est refusée tant que vous ne l'avez pas complété. Voir [Transition](transition.md).
4. **Série** : ordre, quantités, cycles. Les plateaux modifiés sont retranchés tout seuls.
5. **Générer le G-code** (`Ctrl+G`), ou envoyez la série à une ou plusieurs imprimantes.

## Fonctions

- **Relancer :** tapez les pièces à faire (`37-`, `3, 12, 40-45`) : seules celles-là sont générées, avec leurs numéros d'origine. Si la page **Imprimante** a suivi l'impression, la liste est proposée après un arrêt. L'imprimante lit un peu en avance sur la buse : vérifiez la dernière pièce.
- **Numéros et contrôles :** un numéro différent sur chaque pièce, en relief sur un dessus plat, et une pause toutes les N pièces. Le numéro ne peut pas être gravé : toutes les impressions d'un plateau partagent le même corps.
- **Quantité la plus rapide :** pour une quantité donnée, chaque nombre de copies qui rentre est vraiment tranché et comparé, transitions comprises. Dans le menu des plateaux.
- **Coût par pièce :** matière, machine, électricité, main-d'œuvre, ratés, puis un prix de vente. Une valeur que vous n'avez pas donnée est signalée comme manquante, jamais devinée. Aucune taxe n'est comprise.
- **Risques d'éjection :** pièces hautes et étroites, tenues par une bordure, avec des supports, ou qui touchent le plateau sur une grande surface. Les seuils sont des valeurs de départ : réglez-les d'après vos essais.

## Comment les plateaux s'enchaînent

- Chaque corps fixe ses propres modes et températures, et commence et finit rétracté : n'importe quel ordre est valable.
- Avec les étiquettes d'objets de Klipper, un objet annulé sur une pièce ne l'est pas sur la suivante.

## Limites

- **Essayez d'abord une transition à froid et sans pièce.** Le logiciel ne simule pas votre machine.
- Une série qui tourne seule peut casser une machine si une pièce reste sur le plateau : voir [Sécurité](safety.md).

## Voir aussi

[Planning et coûts](planning.md) · [Le fichier .celeau](celeau-file.md) · [File d'impression](print_queue.md) · [Épaisseur mini pour le tapis](belt_peel.md)
