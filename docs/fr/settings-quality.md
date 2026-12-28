[Documentation](index.md) › Tous les réglages

# Réglages : Qualité

Tous les réglages de cet onglet : ce qu'ils font, leur valeur de départ, leurs limites.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

## Couches

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="layer_height"></a>**Hauteur de couche**<br>`layer_height` | Plage usuelle : 25 % à 75 % du diamètre de buse. Avec un seul filament, chaque objet peut avoir la sienne. Aussi pour un seul objet. | 0.2 mm | 0.03 – 15 |
| <a id="first_layer_height"></a>**Hauteur première couche**<br>`first_layer_height` | Une première couche épaisse pardonne un plateau pas tout à fait plat. En général, 50 % à 75 % du diamètre de buse. | 0.2 mm | 0.05 – 15 |
| <a id="adaptive_layers"></a>**Couches adaptatives**<br>`adaptive_layers` | Couches plus fines sur les pentes douces, plus épaisses sur les parois verticales. Aussi pour un seul objet. | éteint |  |
| <a id="adaptive_quality"></a>**Marche max**<br>`adaptive_quality` | Plus haute marche acceptée sur une pente. Aussi pour un seul objet. | 0.08 mm | 0.01 – 5 |
| <a id="adaptive_min_height"></a>**Hauteur adaptative min**<br>`adaptive_min_height` | Couche la plus fine que les couches adaptatives peuvent utiliser. Aussi pour un seul objet. | 0.08 mm | 0.03 – 15 |
| <a id="adaptive_max_height"></a>**Hauteur adaptative max**<br>`adaptive_max_height` | Couche la plus épaisse que les couches adaptatives peuvent utiliser : 75 % du diamètre de buse au plus. Aussi pour un seul objet. | 0.28 mm | 0.05 – 15 |
| <a id="exact_height"></a>**Hauteur exacte de la pièce**<br>`exact_height` | Les quatre dernières couches deviennent un peu plus fines ou plus épaisses, 12 % au plus. Quand tous les objets ont les mêmes couches, c'est le plus haut qui décide. Avec un seul filament. Aussi pour un seul objet. | éteint |  |

## Largeur de ligne

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="first_layer_width"></a>**Première couche**<br>`first_layer_width` | 0 = automatique, d'après le diamètre de buse. | auto | 0 – 40 |
| <a id="outer_wall_width"></a>**Paroi externe**<br>`outer_wall_width` | 0 = automatique, d'après le diamètre de buse. Aussi pour un seul objet. | auto | 0 – 40 |
| <a id="inner_wall_width"></a>**Parois internes**<br>`inner_wall_width` | 0 = automatique, d'après le diamètre de buse. Aussi pour un seul objet. | auto | 0 – 40 |
| <a id="infill_width"></a>**Remplissage**<br>`infill_width` | 0 = automatique, d'après le diamètre de buse. Aussi pour un seul objet. | auto | 0 – 40 |
| <a id="solid_infill_width"></a>**Remplissage plein**<br>`solid_infill_width` | 0 = automatique, d'après le diamètre de buse. Aussi pour un seul objet. | auto | 0 – 40 |
| <a id="top_surface_width"></a>**Surface supérieure**<br>`top_surface_width` | 0 = automatique, d'après le diamètre de buse. Aussi pour un seul objet. | auto | 0 – 40 |
| <a id="support_width"></a>**Support**<br>`support_width` | 0 = automatique, d'après le diamètre de buse. Aussi pour un seul objet. | auto | 0 – 40 |

## Couture

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="seam_position"></a>**Position de la couture**<br>`seam_position` | Où chaque paroi commence et finit. Alignée : une seule ligne, facile à cacher ou à poncer. Arrière : derrière. La plus proche : plus rapide. Aléatoire : pas de ligne, mais des points partout. Aussi pour un seul objet. | Alignée | Alignée, Au plus près, Arrière, Aléatoire |
| <a id="scarf_seam"></a>**Couture en biseau sur les parois lisses**<br>`scarf_seam` | Demande un pressure advance et un débit bien réglés : sinon la pente se voit plus que la couture qu'elle remplace. Aussi pour un seul objet. | éteint |  |
| <a id="scarf_length"></a>**Longueur du biseau**<br>`scarf_length` | Plus long : une pente plus douce, moins visible. Aussi pour un seul objet. | 12 mm | 2 – 100 |
| <a id="scarf_angle"></a>**Angle vif à partir de**<br>`scarf_angle` | Au-dessus de cet angle à la couture, la couture habituelle est gardée. Aussi pour un seul objet. | 35 ° | 5 – 180 |

## Précision

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="xy_compensation"></a>**Compensation XY**<br>`xy_compensation` | Agrandit (+) ou réduit (-) chaque contour. Aussi pour un seul objet. | 0 mm | -1 – 1 |
| <a id="elephant_foot"></a>**Compensation pied d'éléphant**<br>`elephant_foot` | Réduit la première couche, écrasée sur le plateau. Aussi pour un seul objet. | 0.1 mm | 0 – 5 |
| <a id="bridge_flow"></a>**Débit des ponts**<br>`bridge_flow` | Plastique poussé au-dessus du vide. Un peu moins tend les fils et les fait moins pendre. Aussi pour un seul objet. | 100 % | 50 – 150 |
| <a id="hole_compensation"></a>**Agrandir les trous de**<br>`hole_compensation` | Sur le diamètre. Trous verticaux seulement : ce qui manque entre le modèle et le pied à coulisse. Aussi pour un seul objet. | 0 mm | -1 – 1 |
| <a id="hole_max"></a>**Trous jusqu'à**<br>`hole_max` | Diamètre du plus grand trou agrandi. 0 = tous. Aussi pour un seul objet. | 0 mm | 0 – 1000 |

## Lissage

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="ironing"></a>**Lisser les surfaces supérieures**<br>`ironing` | La buse repasse sur les dessus plats, presque sans plastique, pour les lisser. Lent. Aussi pour un seul objet. | éteint |  |
| <a id="ironing_spacing"></a>**Espacement du lissage**<br>`ironing_spacing` | Distance entre deux passages. Plus petite : plus lisse et plus long. Aussi pour un seul objet. | 0.1 mm | 0.03 – 5 |
| <a id="ironing_flow"></a>**Débit du lissage**<br>`ironing_flow` | Plastique poussé pendant le lissage. Trop laisse des bourrelets, trop peu laisse des trous. Aussi pour un seul objet. | 12 % | 0 – 50 |
