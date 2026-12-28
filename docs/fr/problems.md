<!-- words: erreur message dépannage faq ne démarre pas lent fils décollement -->
[Documentation](index.md) › Bon à savoir

# Problèmes et messages

Ce que veut dire un message, et ce qu'on peut essayer.

## Avant le tranchage

| Message | Que faire |
| --- | --- |
| hors du plateau | déplacer la pièce, **Ranger** (`A`), ou [la couper pour qu'elle rentre](fit_bed.md) |
| chevauche un autre objet | **Ranger**, ou déplacer l'un des deux |
| … mm de haut, l'imprimante s'arrête à … | coucher la pièce, la réduire, ou corriger la hauteur dans les réglages de l'imprimante |
| au-dessus de la limite d'éjection | la tête pourrait heurter la pièce pendant l'éjection : pièce plus basse, ou autre transition |
| Des lignes de … mm sont trop larges pour une buse de … mm | mettre les largeurs de ligne sur `auto`, ou choisir un profil fait pour votre buse |
| Vase en spirale : gardez un seul objet sur le plateau | un objet par plateau dans ce mode |
| Fait avec le plugin « … », qui n'est pas là | l'installer, ou enregistrer sans lui : ses réglages sont alors perdus |

## Le tranchage s'arrête

- **Une valeur est inconnue dans une macro :** le G-code de début lu dans votre fichier demande quelque chose que ce logiciel ne connaît pas. Son nom est dans le message : remplacez-le par un nombre, dans les réglages de l'imprimante.
- **Un plugin a échoué :** son nom est dans le message. Éteignez-le pour trancher sans lui.

## La fenêtre

- **La vue 3D est vide ou noire :** mettez à jour le pilote de la carte graphique. Il faut OpenGL 3.3.
- **Elle ne démarre plus après un plugin :** relancez, les plugins sont laissés de côté. Ou `CeleauSlicer --no-plugins`.
- **Windows refuse de supprimer ou de mettre à jour le programme :** une application d'IA le garde ouvert. Voir [Imprimer en discutant avec une IA](assistant.md).

## L'imprimante ne répond pas

1. Même réseau, bonne adresse ? Essayez-la dans un navigateur web.
2. Bambu Lab : LAN Only **et** mode développeur doivent être allumés, et le code d'accès est celui affiché en ce moment.
3. Ensuite, voir [Connecter une imprimante](connect.md).

## L'impression n'est pas bonne

| Ce que vous voyez | À essayer d'abord |
| --- | --- |
| La pièce se décolle du plateau | nettoyer le plateau, première couche plus lente et plus proche, bordure ou [radeau](raft.md) |
| Des fils entre les pièces | sécher le filament, puis le [banc](benches.md) des fils |
| Des trous trop petits | [Trous à la cote](holes.md) |
| Des coins qui se relèvent | bordure, [pare-vent](draft_shield.md), un caisson |
| Des vides entre les lignes | le banc de débit, puis [Peser les pièces](weigh_parts.md) |
| Des bosses aux angles | le banc d'avance de pression |

## Dites-le-nous

Un message pas clair, un plantage, un mauvais G-code : [ouvrez un ticket](https://github.com/Celeautech-Lab/CeleauSlicer/issues/new/choose), avec le plus petit fichier `.celeau` qui le montre.
