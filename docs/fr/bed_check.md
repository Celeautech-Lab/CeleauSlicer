<!-- words: caméra pièce restée éjection plateau vide -->
[Documentation](index.md) › Production en série

# Contrôle du plateau vide

Après chaque éjection, compare l'image de la caméra à un plateau vide. Vide : la série continue toute seule. Sinon l'imprimante reste en pause et vous êtes prévenu. Sur la page Imprimante, sous la caméra.

> **Pas testé avec une vraie caméra.** Essayé seulement avec des images fabriquées et une imprimante simulée.

*Un plugin : éteint tant que vous ne l'allumez pas dans la page Plugins.*

## Comment faire

1. Connectez une imprimante Klipper dont la caméra est déclarée dans Mainsail ou Fluidd.
2. Sur la page **Imprimante**, sous la caméra, ouvrez **Contrôle du plateau vide**.
3. Dessinez la zone à surveiller : le plateau seul, rien qui bouge derrière.
4. Plateau vide et tête garée comme dans une pause de la série, appuyez sur **Le plateau est vide : l'apprendre**. Recommencez avec une autre lumière.
5. Posez votre plus petite pièce sur le plateau, dans la couleur qui se voit le moins. Elle doit être vue : avant cela, le contrôle ne peut pas être allumé.

Pendant une série, l'imprimante se met en pause après chaque éjection. La série ne reprend que si l'image ressemble à un plateau vide.

## Limites

- Klipper seulement : les autres ne disent pas où elles en sont dans le fichier.
- Dans le doute, l'imprimante reste en pause. Une fausse alerte coûte du temps ; une pièce oubliée peut casser la machine.
- Avec une [balance](scales.md) sous les pièces, les deux doivent être d'accord avant que la série continue.
- La surveillance s'arrête quand l'application est fermée : l'imprimante reste alors en pause à la pièce suivante.

## Voir aussi

<!-- see: belt_peel print_queue skip_object -->
[Épaisseur mini pour le tapis](belt_peel.md) · [File d'impression](print_queue.md) · [Abandonner un objet en cours d'impression](skip_object.md)
