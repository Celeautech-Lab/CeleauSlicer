[Documentation](index.md) › Tous les réglages

# Réglages : Spécial

Tous les réglages de cet onglet : ce qu'ils font, leur valeur de départ, leurs limites.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

## Modes spéciaux

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="spiral_vase"></a>**Vase en spirale**<br>`spiral_vase` | Une seule paroi continue qui monte, sans dessus ni remplissage. Un seul objet. Aussi pour un seul objet. | éteint |  |
| <a id="fuzzy_skin"></a>**Surface texturée**<br>`fuzzy_skin` | La paroi externe tremble : une peau rugueuse qui cache les couches. Aussi pour un seul objet. | éteint |  |
| <a id="fuzzy_skin_thickness"></a>**Épaisseur de texture**<br>`fuzzy_skin_thickness` | De combien la paroi s'écarte du modèle. Aussi pour un seul objet. | 0.3 mm | 0 – 2 |
| <a id="part_numbers"></a>**Numéroter chaque pièce**<br>`part_numbers` | Imprime un numéro différent en relief sur le dessus plat de chaque pièce de la série. | éteint |  |
| <a id="part_number_size"></a>**Hauteur des chiffres**<br>`part_number_size` | Hauteur du numéro imprimé sur chaque pièce d'une série. | 5 mm | 2 – 50 |
| <a id="fuzzy_skin_distance"></a>**Pas de la texture**<br>`fuzzy_skin_distance` | Distance moyenne entre deux tremblements. Aussi pour un seul objet. | 0.6 mm | 0.1 – 5 |
| <a id="pause_heights"></a>**Pause à ces hauteurs**<br>`pause_heights` | En mm, séparées par des espaces, par exemple 12.4 20. L'imprimante s'arrête avant la première couche au-dessus. Dans une série, chaque pièce s'y arrête. | — |  |
| <a id="one_by_one"></a>**Imprimer les objets l'un après l'autre**<br>`one_by_one` | Les plus bas d'abord. Pas avec plusieurs filaments. | éteint |  |
| <a id="first_layers_first"></a>**Premières couches de tous les objets d'abord**<br>`first_layers_first` | Vous surveillez toutes les premières couches au début, puis chaque objet est terminé à son tour. | éteint |  |

## Surfaces supérieures courbes

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="curved_tops"></a>**Suivre la pente des surfaces supérieures**<br>`curved_tops` | Pas pour toutes les imprimantes : entrez d'abord le dégagement de votre buse dans les réglages de l'imprimante. La buse redescend entre des choses déjà imprimées : restez à côté pour les premières impressions. | éteint |  |
| <a id="curved_sheets"></a>**Passes courbes**<br>`curved_sheets` | Nombre de passes qui suivent la surface. Elles comptent parmi les couches du dessus ; deux couches plates au moins les portent. | 2 | 1 – 8 |
| <a id="curved_slope"></a>**Pente maximale suivie**<br>`curved_slope` | Jamais plus que l'angle de la buse. Au-dessus de 25° environ, les marches sont déjà plus étroites qu'une ligne : peu à gagner, et le dessous plat de la buse racle les lignes situées plus haut. | 20 ° | 1 – 60 |
| <a id="curved_speed"></a>**Vitesse sur les pentes**<br>`curved_speed` | Encore réduite là où Z dépasserait la vitesse de déplacement vertical. | 30 mm/s | 1 – 500 |
