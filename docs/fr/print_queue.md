<!-- words: file d'attente ferme programmer plusieurs imprimantes nuit -->
[Documentation](index.md) › Production en série

# File d'impression

Des fichiers qui partent l'un après l'autre, sur une ou plusieurs imprimantes, tout de suite ou à partir d'une heure donnée. Rien ne démarre avant que vous confirmiez que le plateau est vide, sauf sur une imprimante qui le vide elle-même.

> **Pas testé sur une vraie imprimante.** Essayé seulement avec des imprimantes simulées.

*Un plugin : éteint tant que vous ne l'allumez pas dans la page Plugins.*

## Comment faire

1. Connectez les imprimantes sur la page **Imprimante**.
2. Ouvrez la page **File d'attente**, ajoutez les fichiers dans l'ordre, choisissez les imprimantes et, si vous voulez, une heure de départ.
3. Après chaque impression, confirmez que le plateau est vide. Une imprimante déclarée comme vidant son plateau toute seule continue sans vous, et seulement après une impression allée à son terme.

## Limites

- La file n'avance que si l'application est ouverte et l'ordinateur éveillé. Elle est arrêtée à chaque démarrage.
- Elle lance des impressions sans personne à côté : voir [Sécurité](safety.md).

## Voir aussi

<!-- see: bed_check push_off print_log connect -->
[Contrôle du plateau vide](bed_check.md) · [Éjection par la tête d'impression](push_off.md) · [Journal d'impression](print_log.md) · [Connecter une imprimante](connect.md)
