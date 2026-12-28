<!-- words: éjecter avec la buse tête sans matériel poussoir -->
[Documentation](index.md) › Production en série

# Éjection par la tête d'impression

Écrit la transition qui refroidit le plateau, puis pousse les pièces vers l'avant avec la buse : une série sans tapis ni matériel ajouté, sur une Bambu Lab, une Prusa ou une Klipper. Menu Plus. À essayer d'abord à froid et sans pièce.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Un plugin : éteint tant que vous ne l'allumez pas dans la page Plugins.*

## Comment faire

1. Ouvrez **Plus** → **Éjecter avec la tête…** et remplissez les valeurs : température à attendre, hauteur, vitesse, longueur de poussée.
2. Lisez le texte. C'est une transition comme les autres : utilisez-la telle quelle, ou copiez-la pour la modifier.
3. **Essayez-la à froid, sans pièce, une main sur l'interrupteur.** Puis avec une petite pièce.

## Limites

- La tête sert de poussoir : rien ne doit se trouver devant le plateau.
- Une pièce qui tient trop bien peut tordre la tête ou faire perdre des pas aux axes.

## Voir aussi

<!-- see: transition belt_peel safety -->
[Transition](transition.md) · [Épaisseur mini pour le tapis](belt_peel.md) · [Sécurité](safety.md)
