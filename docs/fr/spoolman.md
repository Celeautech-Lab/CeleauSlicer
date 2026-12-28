<!-- words: bobine stock inventaire reste -->
[Documentation](index.md) › Production en série

# Bobines (Spoolman)

Relie chaque filament à une bobine de votre serveur Spoolman : prévient quand la bobine est trop courte pour la série, et décompte ce que chaque impression a utilisé. Réseau local seulement.

> **Pas testé sur une vraie imprimante.** Essayé seulement avec des imprimantes simulées.

*Un plugin : éteint tant que vous ne l'allumez pas dans la page Plugins.*

## Comment faire

1. Donnez l'adresse de votre serveur Spoolman dans **Réglages** → **Bobines (Spoolman)** (port 7912 par défaut).
2. Sur le plateau, ouvrez **Plus** → **Bobines…** et reliez chaque filament de la série à une bobine.
3. Avant une série, le logiciel prévient quand une bobine est trop courte.

Ce qu'une impression a consommé n'est décompté qu'une fois : par Moonraker s'il est relié à Spoolman, sinon d'ici.

## Limites

- Réseau local seulement. Seuls l'adresse et le choix des bobines sont gardés, sur cet ordinateur.
- Spoolman est un autre logiciel, gratuit, à installer vous-même.

## Voir aussi

<!-- see: print_log profiles -->
[Journal d'impression](print_log.md) · [Profils](profiles.md)
