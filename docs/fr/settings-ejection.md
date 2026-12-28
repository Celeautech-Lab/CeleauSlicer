[Documentation](index.md) › Tous les réglages

# Réglages : Éjection

Tous les réglages de cet onglet : ce qu'ils font, leur valeur de départ, leurs limites.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

## Contrôles

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="eject_slenderness"></a>**Hauteur / largeur de base max**<br>`eject_slenderness` | Au-delà, la pièce peut basculer. Valeur de départ, à régler d'après vos essais. 0 = non vérifié. | 3 | 0 – 50 |
| <a id="eject_max_contact"></a>**Surface de contact max**<br>`eject_max_contact` | Plus grande surface qui se décolle à coup sûr, à mesurer sur votre machine. 0 = non vérifié. | 0 cm² | 0 – 10000 |

## Séquence

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="eject_lift"></a>**Levée avant l'éjection**<br>`eject_lift` | Ne dépasse jamais le haut de la machine. | 10 mm | 0 – 500 |
| <a id="eject_standby"></a>**Buse pendant l'attente**<br>`eject_standby` | Limite le suintement pendant le refroidissement. | 150 °C | 0 – 300 |
| <a id="eject_floor"></a>**Température de décollement min**<br>`eject_floor` | Plancher de sécurité : sous la température ambiante, l'imprimante attendrait sans fin. | 30 °C | 0 – 100 |

## Tapis

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="belt_stepper"></a>**Nom du moteur**<br>`belt_stepper` | Nom de la section [manual_stepper] dans printer.cfg. | — |  |
| <a id="belt_speed"></a>**Vitesse**<br>`belt_speed` | Vitesse du tapis pendant l'éjection. | 20 mm/s | 0.1 – 500 |
| <a id="belt_exit"></a>**Distance pour quitter un trou**<br>`belt_exit` | De combien le tapis avance pour quitter son trou, avant de chercher le suivant. | 8 mm | 0.1 – 500 |
| <a id="belt_travel"></a>**Avance max jusqu'au trou suivant**<br>`belt_travel` | Klipper arrête l'impression si aucun trou n'est trouvé sur cette distance. | 400 mm | 1 – 10000 |
| <a id="belt_steps"></a>**Trous par éjection**<br>`belt_steps` | Plus d'un pour des pièces plus longues que la distance entre deux trous. | 1 | 1 – 50 |
| <a id="belt_axis"></a>**Le tapis avance selon**<br>`belt_axis` | Direction dans laquelle le tapis emporte les pièces. | Y | Y, X |
| <a id="belt_min_thickness"></a>**Épaisseur mini qui se décolle**<br>`belt_min_thickness` | En mm, une valeur par matière, par exemple PLA 1.2 PETG 1.6. Un nombre seul vaut pour toutes. Se mesure avec les pavés de test : menu Plus du plateau. Vide = pas de contrôle. | — |  |
