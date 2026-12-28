<!-- words: exclure objet annuler une pièce klipper -->
[Documentation](index.md) › Production en série

# Abandonner un objet en cours d'impression

Un objet s'est décollé ? Abandonnez-le seul : les autres sont terminés comme prévu. Pour Klipper, avec [exclude_object] dans printer.cfg et le repérage des objets activé dans les réglages de l'imprimante. Un bouton de la page Imprimante.

> **Pas testé sur une vraie imprimante.** Essayé seulement avec des imprimantes simulées.

*Un plugin : éteint tant que vous ne l'allumez pas dans la page Plugins.*

## Comment faire

1. Ajoutez `[exclude_object]` à `printer.cfg`, et allumez les étiquettes d'objets dans les réglages de l'imprimante.
2. Pendant l'impression, appuyez sur le bouton de la page **Imprimante** et choisissez l'objet qui s'est décollé.

Les autres sont terminés comme prévu. Dans une série, l'objet revient à la pièce suivante.

## Limites

- Klipper seulement.

## Voir aussi

<!-- see: bed_check resume_print -->
[Contrôle du plateau vide](bed_check.md) · [Reprendre une impression ratée](resume_print.md)
