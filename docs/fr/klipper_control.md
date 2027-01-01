<!-- words: mainsail fluidd moonraker température macro console déplacement origine ventilateur arrêt d'urgence babystep -->
[Documentation](index.md) › Imprimantes et usage courant

# Commande de Klipper

Températures avec leurs courbes, déplacements, ventilateurs, vitesse et débit, macros, console et fichiers d'une imprimante Klipper. Ajoute la page Commande. Mainsail ou Fluidd restent utiles pour la configuration et les mises à jour.

> **Pas testé sur une vraie imprimante.** Essayé seulement avec des imprimantes simulées.

*Un plugin : éteint tant que vous ne l'allumez pas dans la page Plugins.*

## Comment faire

1. Connectez une imprimante Klipper sur la page **Imprimante**, puis ouvrez la page **Commande**.
2. **Températures :** tapez une consigne, puis **Régler**. Les courbes montrent les 20 dernières minutes.
3. **Déplacements :** choisissez un pas, puis un axe. Regardez la machine : rien ne vérifie que la voie est libre.
4. **Macros :** celles de votre `printer.cfg`. Les noms qui commencent par `_`, et les macros qui remplacent une commande de Klipper, sont cachés.
5. **Console :** ce que dit l'imprimante, et une ligne pour taper du G-code.

## Pendant une impression

- Les déplacements, la prise d'origine et le lancement d'un autre fichier sont bloqués.
- La vitesse, le débit, les ventilateurs et la hauteur de la buse se changent tout de suite.
- Une macro, une commande tapée ou une température demande une confirmation, une fois par impression.

## Arrêt d'urgence

Il est aussi sur la page **Imprimante**, même quand ce plugin est éteint. Il coupe les moteurs et la chauffe, sans rien demander. Il faut ensuite redémarrer Klipper, depuis la page Commande. Il passe par le réseau : l'interrupteur de la machine est plus sûr.

## Limites

- Klipper avec Moonraker seulement. Rien ne change pour les autres imprimantes.
- Pas ici : `printer.cfg`, les mises à jour, les courbes de calibration, les timelapses. **Ouvrir Mainsail** montre la page de l'imprimante.
- L'application doit rester ouverte pour afficher quelque chose. L'impression, elle, n'en a pas besoin.

## Voir aussi

<!-- see: connect scales bed_mesh skip_object -->
[Connecter une imprimante](connect.md) · [Balances](scales.md) · [Planéité du plateau](bed_mesh.md) · [Abandonner un objet en cours d'impression](skip_object.md)
