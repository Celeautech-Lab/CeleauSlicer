<!-- words: éjection gcode entre les pièces tapis macro variable -->
[Documentation](index.md) › Plusieurs impressions à la suite

# Transition

Le G-code entre deux pièces : lever la buse, attendre que le plateau refroidisse, retirer la pièce, préparer la suivante.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

1. Sur la page **Transition**, choisissez un préréglage, ou faites-en un par machine.
2. Remplacez `<SET_EJECTION_OR_PAUSE>` par votre éjection, ou par une pause pour retirer la pièce à la main. **Insérer un bloc** donne des blocs tout prêts : remplacez-y chaque valeur `<SET_…>`.
3. Tapez la **Durée mesurée d'une transition** : le planning s'en sert.
4. **Testez-la à froid, sans pièce**, l'arrêt d'urgence à portée de main. Puis avec une petite pièce.

## Trois façons de retirer une pièce

- **Un tapis :** l'assistant d'éjection écrit la transition et la macro Klipper `EJECT_PART` correspondante d'après le profil de l'imprimante. Elle refroidit le plateau jusqu'au décollement, avance le tapis jusqu'à son prochain trou, puis réchauffe.
- **La tête d'impression** pousse la pièce : voir [Éjection par la tête d'impression](push_off.md).
- **Une balance** peut ensuite vérifier qu'elle est arrivée : voir [Balances](scales.md).
- **Quelqu'un :** une pause, sur Klipper ou Marlin.

## Variables

Elles sont remplacées par les valeurs de la pièce qui vient d'être imprimée :

| Variable | Valeur |
| --- | --- |
| `{PART_INDEX}`, `{PART_COUNT}` | numéro de la pièce, nombre de pièces |
| `{PART_NAME}` | nom du fichier de la pièce |
| `{CYCLE}`, `{CYCLE_COUNT}` | cycle en cours, nombre de cycles |
| `{RELEASE_TEMP}` | température de décollement, en °C |
| `{PART_HEIGHT}` | hauteur, en mm |
| `{CONTACT_AREA}` | contact avec le plateau, en mm² |
| `{PART_MASS}` | masse de ce qui est imprimé, en g, jupe et supports compris |

Les quatre dernières valent pour les pièces tranchées ici. `{PART_MASS}` marche aussi avec un G-code qui dit `; filament used [g] = …`.

## Limites

- Vérifiez le mode de positionnement (`G90` / `G91`, `M82` / `M83`) à la fin de votre bloc.
- Une transition qui prend l'origine Z avec une pièce sur le plateau est signalée : la buse peut descendre dessus.
- La macro `EJECT_PART` n'a jamais tourné sur une machine.
