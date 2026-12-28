<!-- words: peindre supports couture couleur modificateur négatif bloqueur -->
[Documentation](index.md) › Préparer un plateau

# Pinceau et volumes

Dire à la main où vont les supports, la couture, les couleurs ou un autre remplissage.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

## Pinceau

Bouton de la barre d'outils, ou `P`. Choisissez ce que vous peignez, puis la taille du pinceau :

- **Support** et **Pas de support :** forcer ou interdire les supports à cet endroit ;
- **Couture :** où va le début de chaque paroi ;
- **Couleur :** un des filaments de la série, au pinceau, sur une face entière, ou sur une bande de hauteur ;
- **Effacer.**

## Volumes

Un cube, un cylindre ou une sphère qui **n'est pas imprimé**, et change ce qu'il traverse :

| Volume | Ce qu'il fait |
| --- | --- |
| **Volume négatif** | enlève de la matière |
| **Bloqueur de supports**, **Forceur de supports** | jamais de support ici, ou toujours |
| **Zone de remplissage** | une autre densité de remplissage |
| **Zone de réglages** | presque n'importe quel réglage : voir [Zone de réglages](settings_zone.md) |

## Limites

- La peinture suit la pièce, mais pas un nouveau maillage : couper ou simplifier l'enlève.
