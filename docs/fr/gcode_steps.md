<!-- words: post-traitement script rechercher remplacer -->
[Documentation](index.md) › Imprimantes et usage courant

# Remplacements et scripts après le tranchage

Remplace des textes dans le G-code, écrits dans les réglages de l'imprimante ; puis lance vos propres programmes sur chaque fichier enregistré ou envoyé. Les programmes restent sur cet ordinateur : jamais écrits dans un profil ni dans une série.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Un plugin : éteint tant que vous ne l'allumez pas dans la page Plugins.*

## Comment faire

- **Remplacements :** dans les réglages de l'imprimante, groupe **G-code**, un par ligne : `ce qu'on cherche --> ce qu'on écrit`. Entre barres obliques, c'est une expression régulière : `/^M106 S(\d+)$/ --> M106 P1 S\1`.
- **Scripts :** dans **Réglages** → **Scripts après le tranchage**, vos propres programmes, lancés sur chaque fichier de G-code enregistré ou envoyé.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="gcode_replace"></a>**Remplacements**<br>`gcode_replace` | Un par ligne : ce qu'il faut trouver --> ce qu'il faut écrire. Entre barres obliques, c'est une expression régulière : /^M106 S(\d+)$/ --> M106 P1 S\1. Appliqué à tout le fichier de chaque plateau. | — |  |
<!-- /settings -->

## Limites

- Ce qu'ils écrivent n'est pas vérifié : lisez le G-code avant la première impression.
- Les programmes restent sur cet ordinateur : ils ne sont jamais écrits dans un profil ni dans une série.

## Voir aussi

<!-- see: printer safety -->
[Décrire son imprimante](printer.md) · [Sécurité](safety.md)
