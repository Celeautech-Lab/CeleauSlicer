[Documentation](index.md) › Tous les réglages

# Réglages : Support

Tous les réglages de cet onglet : ce qu'ils font, leur valeur de départ, leurs limites.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

## Support

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="support_enable"></a>**Générer des supports**<br>`support_enable` | Quelque chose est imprimé sous ce qui pend dans le vide, à retirer ensuite. Aussi pour un seul objet. | éteint |  |
| <a id="support_type"></a>**Type**<br>`support_type` | Arbre : moins de plastique, se retire facilement. Normal : plus stable sous un grand plafond plat. Aussi pour un seul objet. | Arbre | Arbre, Normal |
| <a id="support_threshold"></a>**Angle de surplomb**<br>`support_threshold` | Les pentes plus proches de l'horizontale que cet angle sont supportées. Aussi pour un seul objet. | 40 ° | 1 – 89 |
| <a id="support_plate_only"></a>**Depuis le plateau seulement**<br>`support_plate_only` | Aucun support ne repose sur la pièce : plus propre, mais des endroits peuvent rester sans support. Aussi pour un seul objet. | éteint |  |
| <a id="support_density"></a>**Densité (normal)**<br>`support_density` | Part de plastique dans les supports normaux. Aussi pour un seul objet. | 15 % | 2 – 100 |
| <a id="support_z_gap"></a>**Jeu vertical**<br>`support_z_gap` | Arrondi à la couche entière supérieure. Aussi pour un seul objet. | 0.2 mm | 0 – 15 |
| <a id="support_xy_gap"></a>**Jeu horizontal**<br>`support_xy_gap` | Espace entre les supports et les côtés de la pièce. Plus grand : se retire plus facilement. Aussi pour un seul objet. | 0.6 mm | 0 – 30 |
| <a id="support_interface_layers"></a>**Couches d'interface**<br>`support_interface_layers` | Couches plus denses juste sous la pièce : un dessous plus lisse. Aussi pour un seul objet. | 2 | 0 – 20 |
| <a id="support_interface_density"></a>**Densité de l'interface**<br>`support_interface_density` | Part de plastique dans ces couches. Aussi pour un seul objet. | 80 % | 5 – 100 |
| <a id="support_tip_distance"></a>**Écart des pointes d'arbre**<br>`support_tip_distance` | Distance entre les points où les branches tiennent la pièce. Aussi pour un seul objet. | 3 mm | 0.5 – 20 |
| <a id="support_branch_diameter"></a>**Diamètre max des branches**<br>`support_branch_diameter` | Plus grand diamètre d'une branche, près du plateau. Aussi pour un seul objet. | 5 mm | 1 – 100 |
| <a id="support_skip_bridges"></a>**Laisser les ponts sans support**<br>`support_skip_bridges` | Moins de support à enlever, mais le dessous d'un pont s'affaisse un peu : essayez avec une pièce de test. Aussi pour un seul objet. | éteint |  |
| <a id="support_bridge_max"></a>**Plus long pont sans support**<br>`support_bridge_max` | Trouvez la vôtre avec le banc des ponts. Aussi pour un seul objet. | 15 mm | 0 – 200 |
| <a id="arc_overhangs"></a>**Surplombs en arcs, sans support**<br>`arc_overhangs` | Expérimental. Seulement les surplombs plats plus larges que les parois ; ce qui est tenu aux deux bouts reste un pont. Les arcs sont imprimés avant les parois. Essayez d'abord sur une petite pièce, avec une matière qui supporte bien le ventilateur, aussi froide qu'elle coule encore. Aussi pour un seul objet. | éteint |  |
| <a id="arc_speed"></a>**Vitesse des arcs**<br>`arc_speed` | 5 mm/s est la valeur utilisée par l'auteur de la méthode avec du PLA. Moins vite si les arcs s'affaissent. Aussi pour un seul objet. | 5 mm/s | 0.5 – 100 |
| <a id="arc_spacing"></a>**Écart entre les arcs**<br>`arc_spacing` | En pourcentage du diamètre de buse : sous 100, chaque fil appuie contre le précédent. Aussi pour un seul objet. | 90 % | 40 – 120 |
| <a id="arc_reach"></a>**Plus longue portée des arcs**<br>`arc_reach` | Plus loin du bord soutenu, les supports habituels sont utilisés s'ils sont activés. 0 = sans limite. Aussi pour un seul objet. | 0 mm | 0 – 1000 |

## Adhérence

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="skirt_loops"></a>**Tours de jupe**<br>`skirt_loops` | Lignes autour du plateau, avant les pièces : elles amorcent le débit du plastique. 0 = aucune. | 1 | 0 – 50 |
| <a id="skirt_distance"></a>**Distance de la jupe**<br>`skirt_distance` | Distance entre la jupe et les pièces. | 4 mm | 0 – 100 |
| <a id="brim_width"></a>**Largeur de bordure**<br>`brim_width` | Une bordure tient mieux mais complique l'éjection et le nettoyage. Aussi pour un seul objet. | 0 mm | 0 – 100 |
| <a id="brim_gap"></a>**Jeu de la bordure**<br>`brim_gap` | Espace laissé entre la bordure et la pièce : elle se retire plus facilement. Aussi pour un seul objet. | 0.1 mm | 0 – 2 |
| <a id="brim_ears"></a>**Bordure aux coins seulement**<br>`brim_ears` | La largeur de bordure est le rayon des disques. Une pièce ronde n'a pas de coin, donc pas de bordure. Aussi pour un seul objet. | éteint |  |
| <a id="brim_ears_angle"></a>**Coins plus fermés que**<br>`brim_ears_angle` | Seuls les angles plus vifs que cela reçoivent un disque. Aussi pour un seul objet. | 125 ° | 20 – 175 |
| <a id="draft_shield"></a>**Paravent**<br>`draft_shield` | Une ligne, à la distance de la jupe. Avec un seul filament, et pas avec des objets imprimés l'un après l'autre. | éteint |  |
| <a id="draft_shield_height"></a>**Hauteur du paravent**<br>`draft_shield_height` | 0 = aussi haut que les pièces. | 0 mm | 0 – 5000 |
| <a id="raft_layers"></a>**Couches de raft**<br>`raft_layers` | 0 = pas de raft. La dernière est pleine, les autres sont ajourées. 3 convient dans la plupart des cas. | 0 | 0 – 20 |
| <a id="raft_expansion"></a>**Raft autour de la pièce**<br>`raft_expansion` | De combien le radeau dépasse de la pièce. Plus grand : tient mieux, coûte plus. | 3 mm | 0 – 50 |
| <a id="raft_gap"></a>**Jeu au-dessus du raft**<br>`raft_gap` | Vide laissé entre le raft et la pièce. Plus grand : se décolle mieux, avec un dessous plus rugueux. | 0.2 mm | 0 – 5 |

## Contrôle avant impression

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="print_check"></a>**Chercher ce qui peut rater**<br>`print_check` | Montré dans l'aperçu. Ne change rien au G-code. | allumé |  |
