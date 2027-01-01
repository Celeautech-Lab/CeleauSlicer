<!-- words: balance poids capteur de force hx711 granulés trémie purge bac celeauguard masse pièce éjectée contrôle -->
[Documentation](index.md) › Production en série

# Balances

Autant de balances que vous voulez sur une imprimante Klipper : pièces éjectées, granulés, chutes de purge, bobine ou autre, chacune avec sa description, ses limites d'avertissement et d'erreur, sa courbe. Une série ne continue que si la pièce est sur la balance. Demande CeleauGuard sur l'imprimante. Ajoute la page Balances.

> **Pas testé sur une vraie imprimante.** Essayé seulement avec des imprimantes simulées.

*Un plugin : éteint tant que vous ne l'allumez pas dans la page Plugins.*

## Ce qu'il faut

- Une imprimante Klipper avec une section `[load_cell nom]` dans `printer.cfg` pour chaque balance : un capteur de force et son amplificateur (un HX711 par exemple).
- **CeleauGuard**, un service qui tourne sur l'imprimante. **Il n'est pas encore publié.** Sans lui, cette page ne montre rien.

## Comment faire

1. Tapez la clé affichée par l'installateur de CeleauGuard.
2. **Ajouter une balance :** nom, description, capteur, et à quoi elle sert.
3. **Étalonner…** avec une masse connue. Klipper redémarre à la fin.
4. **Tare** avec le bac ou la trémie vide, les ventilateurs allumés comme pendant une impression. Le tremblement mesuré à ce moment fixe ce que la balance peut juger.
5. **Essayer…** avec une vraie pièce. Avant cela, la balance ne peut ni mettre en pause ni laisser continuer une série.

## Ce qu'apporte chaque usage

| Usage | Ce qu'il fait |
| --- | --- |
| Pièces éjectées | compare la masse de chaque pièce avec son G-code, compte les bonnes, et arrête la série quand une pièce manque, est trop légère ou trop lourde |
| Granulés | pièces restantes avant que la trémie soit vide, avertissement avant une série trop longue, alerte quand elle ne descend plus alors que la vis tourne |
| Chutes de purge | grammes et prix perdus par pièce, alerte quand le bac est plein |
| Bobine, autre chose | limites et courbe |

## Limites de masse

Deux avertissements et deux erreurs, en bas et en haut. Une case vide veut dire pas de limite. Chacune doit durer un certain temps avant d'être signalée, et peut afficher, notifier ou mettre l'impression en pause. Après une pause, vous pouvez continuer : la même alarme n'arrête plus l'impression tant qu'elle n'est pas revenue à la normale.

## Une série qui attend la balance

1. Sur la page **Transition**, après l'éjection, insérez le bloc **Attendre la pièce sur la balance**.
2. Après chaque pièce, l'impression se met en pause. Elle continue quand la masse est bonne.
3. Sinon elle reste en pause. Allez voir, puis choisissez **Peser de nouveau** ou **Le plateau est vide, continuer**.

Avec **La caméra doit être d'accord aussi**, le [contrôle du plateau vide](bed_check.md) doit lui aussi voir un plateau vide. Cette application doit alors rester ouverte.

## Limites

- La masse ne dit rien du gauchissement, de la surface ni des dimensions.
- Un petit morceau resté sur le plateau, plus léger que la tolérance, n'est pas vu : ajoutez la caméra.
- Une pièce proche du tremblement de la balance n'est pas jugée : l'imprimante reste en pause.
- La masse attendue est celle du slicer : la densité du filament doit être juste.
- Ce n'est pas un dispositif de sécurité.

## Voir aussi

<!-- see: weigh_parts bed_check transition klipper_control feed -->
[Peser les pièces](weigh_parts.md) · [Contrôle du plateau vide](bed_check.md) · [Transition](transition.md) · [Commande de Klipper](klipper_control.md) · [Autres diamètres de filament et têtes à granulés](feed.md)
