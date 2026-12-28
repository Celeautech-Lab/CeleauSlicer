[Documentation](index.md) › Tous les réglages

# Réglages : Several filaments

Tous les réglages de cet onglet : ce qu'ils font, leur valeur de départ, leurs limites.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

## Filament de chaque fonction

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="wall_filament"></a>**Parois**<br>`wall_filament` | Numéro d'un filament. 0 = celui de l'objet. Aussi pour un seul objet. | 0 | 0 – 16 |
| <a id="infill_filament"></a>**Remplissage**<br>`infill_filament` | Numéro d'un filament. 0 = celui de l'objet. Aussi pour un seul objet. | 0 | 0 – 16 |
| <a id="support_filament"></a>**Support**<br>`support_filament` | Numéro d'un filament. 0 = un filament déjà utilisé dans la couche, sans changement en plus. Aussi pour un seul objet. | 0 | 0 – 16 |
| <a id="support_interface_filament"></a>**Interface de support**<br>`support_interface_filament` | Numéro d'un filament, par exemple soluble. 0 = comme le support. Aussi pour un seul objet. | 0 | 0 – 16 |
| <a id="paint_depth"></a>**Profondeur des couleurs peintes**<br>`paint_depth` | 0 = aussi profond que les parois, 0,8 mm au moins. Plus profond, la couleur cache mieux ce qui est derrière un filament translucide. Aussi pour un seul objet. | 0 mm | 0 – 20 |

## Purge

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="tower_enable"></a>**Tour de purge**<br>`tower_enable` | Chaque changement de filament y est purgé et amorcé. Sans elle, les premières lignes après un changement sont de couleurs mélangées. | allumé |  |
| <a id="tower_width"></a>**Largeur de la tour**<br>`tower_width` | Largeur de la tour de purge. Sa profondeur découle du volume à purger. | 35 mm | 10 – 200 |
| <a id="tower_brim"></a>**Bordure de la tour**<br>`tower_brim` | Bordure qui tient la tour sur le plateau. | 3 mm | 0 – 30 |
| <a id="tower_speed"></a>**Vitesse de la tour**<br>`tower_speed` | La limite de débit de chaque filament peut la baisser. | 80 mm/s | 1 – 1000 |
| <a id="prime_volume"></a>**Volume d'amorçage**<br>`prime_volume` | Quantité minimale déposée sur la tour après chaque changement. | 20 mm³ | 0 – 1000 |
| <a id="flush_multiplier"></a>**Volumes de purge**<br>`flush_multiplier` | Multiplie tous les volumes du tableau de purge. | 100 % | 0 – 400 |
| <a id="flush_into_infill"></a>**Purger dans le remplissage**<br>`flush_into_infill` | Cache une partie de la purge dans le remplissage : moins de déchets, mais la couleur mélangée peut se voir à travers des parois fines. Seulement entre filaments du même type. | éteint |  |
| <a id="flush_into_support"></a>**Purger dans les supports**<br>`flush_into_support` | Seulement entre filaments du même type. | éteint |  |

## Entre deux matières

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="interlock"></a>**Imbriquer les matières**<br>`interlock` | Pour deux filaments qui ne se soudent pas, TPU et PLA par exemple. Rien n'est visible : les parois, le dessus et le dessous restent tels quels, donc une pièce plus fine que ses parois n'en a pas. Chaque couche proche de la frontière demande alors les deux filaments. Aussi pour un seul objet. | éteint |  |
| <a id="interlock_width"></a>**Largeur des barres**<br>`interlock_width` | Leur hauteur aussi. Deux lignes au moins. Aussi pour un seul objet. | 0.8 mm | 0.2 – 50 |
| <a id="interlock_depth"></a>**Profondeur de chaque côté de la frontière**<br>`interlock_depth` | Deux fois la largeur au moins, pour que les barres se croisent. Aussi pour un seul objet. | 1.6 mm | 0.2 – 100 |

## Couches en alternance

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="mix_filament"></a>**Alterner avec**<br>`mix_filament` | Numéro du filament qui alterne avec celui de l'objet. 0 = aucun. Un changement de filament par tour : la purge et la durée augmentent beaucoup, regardez-les avant d'imprimer. Aussi pour un seul objet. | 0 | 0 – 16 |
| <a id="mix_own_layers"></a>**Couches du filament de l'objet**<br>`mix_own_layers` | Avant que l'autre filament prenne son tour. Aussi pour un seul objet. | 1 | 1 – 100 |
| <a id="mix_other_layers"></a>**Couches de l'autre**<br>`mix_other_layers` | Avant que le filament de l'objet revienne. Aussi pour un seul objet. | 1 | 1 – 100 |
