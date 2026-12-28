<!-- words: delta plateau rond origine centre FlashForge -->
[Documentation](index.md) › Imprimantes et usage courant

# Plateaux ronds et autres origines

Deltas, et machines dont le 0, 0 n'est pas dans le coin avant gauche du plateau, comme les FlashForge. Dans les réglages de l'imprimante, groupe Machine ; lu tout seul dans un fichier fait pour votre imprimante.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Toujours présent.*

## Comment faire

Dans les réglages de l'imprimante, groupe **Machine** :

- **Delta :** allumez **Plateau rond**. Les dimensions du plateau sont alors son diamètre.
- **0, 0 au milieu du plateau** (deltas, FlashForge) : donnez moins la moitié du plateau pour ses bords gauche et avant.

Ces valeurs sont lues toutes seules dans un fichier fait pour votre imprimante.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="bed_round"></a>**Plateau rond**<br>`bed_round` | Plateau X et Plateau Y sont son diamètre. | éteint |  |
| <a id="bed_left"></a>**X du bord gauche du plateau**<br>`bed_left` | Dans les coordonnées de l'imprimante. 0 pour la plupart ; moins la moitié du plateau quand le 0, 0 est au milieu. | 0 mm | -5000 – 5000 |
| <a id="bed_front"></a>**Y du bord avant du plateau**<br>`bed_front` | Dans les coordonnées de l'imprimante. 0 pour la plupart ; moins la moitié du plateau quand le 0, 0 est au milieu. | 0 mm | -5000 – 5000 |
<!-- /settings -->

## Limites

- Une mauvaise origine imprime à un demi-plateau de là : vérifiez les premiers mouvements dans l'aperçu, puis buse haute.

## Voir aussi

<!-- see: printer connect -->
[Décrire son imprimante](printer.md) · [Connecter une imprimante](connect.md)
