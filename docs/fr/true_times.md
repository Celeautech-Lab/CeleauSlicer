<!-- words: estimation durée fausse correction temps -->
[Documentation](index.md) › Production en série

# Durées réelles

Compare chaque impression finie à son estimation, puis corrige les durées de cette imprimante : aperçu, planning, fin prévue. Les impressions avec une pause sont ignorées.

> **Pas testé sur une vraie imprimante.** Essayé seulement avec des imprimantes simulées.

*Toujours présent.*

## Comment faire

Rien à faire : chaque impression suivie jusqu'au bout sur la page **Imprimante** est comparée à son estimation. La médiane des dernières corrige les durées de ce profil d'imprimante, dans l'aperçu, le planning et la fin prévue.

**Réglages** → **Durées réelles** montre la correction, l'éteint ou l'oublie.

## Limites

- Les impressions avec une pause sont laissées de côté.
- Une impression inhabituelle ne fait pas bouger la correction.

## Voir aussi

<!-- see: planning print_log what_if -->
[Planning et coûts](planning.md) · [Journal d'impression](print_log.md) · [Gagner du temps et de la matière](what_if.md)
