[Documentation](index.md) › Tous les réglages

# Réglages : Imprimante

Tous les réglages de cet onglet : ce qu'ils font, leur valeur de départ, leurs limites.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

## Machine

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="bed_x"></a>**Plateau X**<br>`bed_x` | Taille que la buse peut vraiment imprimer, de gauche à droite. | 220 mm | 10 – 5000 |
| <a id="bed_y"></a>**Plateau Y**<br>`bed_y` | Taille que la buse peut vraiment imprimer, d'avant en arrière. | 220 mm | 10 – 5000 |
| <a id="bed_z"></a>**Hauteur**<br>`bed_z` | Plus haute pièce qui rentre. | 250 mm | 10 – 5000 |
| <a id="eject_enable"></a>**Pièces éjectées automatiquement**<br>`eject_enable` | Tapis ou autre éjection automatique : active les contrôles d'éjection. | éteint |  |
| <a id="eject_height"></a>**Hauteur max pour l'éjection**<br>`eject_height` | 0 = non vérifié. | 0 mm | 0 – 5000 |
| <a id="nozzle_diameter"></a>**Diamètre de buse**<br>`nozzle_diameter` | Diamètre du trou. Les couches et les largeurs de ligne en découlent. | 0.4 mm | 0.1 – 25 |
| <a id="gcode_flavor"></a>**Firmware**<br>`gcode_flavor` | Change les commandes d'accélération, de pressure advance et de pause. Pour Smoothieware et Repetier, la pressure advance du filament n'est pas écrite. | Klipper | Klipper, Marlin, RepRapFirmware (Duet), Smoothieware, Repetier |
| <a id="square_corner_velocity"></a>**Vitesse en angle droit**<br>`square_corner_velocity` | Sert seulement à estimer la durée. | 5 mm/s | 0.1 – 100 |
| <a id="object_labels"></a>**Étiquettes d'objets (M486)**<br>`object_labels` | Pour annuler un objet pendant l'impression, avec un firmware qui le permet : Prusa, Marlin avec CANCEL_OBJECTS, RepRapFirmware. Pas pour Klipper. | éteint |  |
| <a id="exclude_objects"></a>**Étiquettes d'objets Klipper**<br>`exclude_objects` | Commandes EXCLUDE_OBJECT : annuler un objet pendant l'impression. Demande [exclude_object] dans printer.cfg. | allumé |  |
| <a id="head_radius"></a>**Dégagement autour de la buse**<br>`head_radius` | Plus grande distance entre la buse et le bord de la tête, ventilateurs compris : à mesurer sur votre machine. Sert à imprimer les objets l'un après l'autre. | 0 mm | 0 – 1000 |
| <a id="head_height"></a>**Dégagement sous le portique**<br>`head_height` | Hauteur entre la pointe de la buse et le point le plus bas de l'axe qui porte la tête : à mesurer sur votre machine. | 0 mm | 0 – 5000 |
| <a id="bed_round"></a>**Plateau rond**<br>`bed_round` | Plateau X et Plateau Y sont son diamètre. | éteint |  |
| <a id="bed_left"></a>**X du bord gauche du plateau**<br>`bed_left` | Dans les coordonnées de l'imprimante. 0 pour la plupart ; moins la moitié du plateau quand le 0, 0 est au milieu. | 0 mm | -5000 – 5000 |
| <a id="bed_front"></a>**Y du bord avant du plateau**<br>`bed_front` | Dans les coordonnées de l'imprimante. 0 pour la plupart ; moins la moitié du plateau quand le 0, 0 est au milieu. | 0 mm | -5000 – 5000 |
| <a id="nozzle_angle"></a>**Angle libre autour de la buse**<br>`nozzle_angle` | Angle entre le plateau et une règle qui touche la pointe de la buse et la première chose au-dessus : bloc de chauffe, chaussette en silicone, conduit d'air. Le plus petit, tout autour. 0 = pas mesuré, les surfaces courbes restent en escalier. | 0 ° | 0 – 80 |
| <a id="nozzle_reach"></a>**Hauteur libre autour de la buse**<br>`nozzle_reach` | Hauteur entre la pointe de la buse et la partie large la plus basse de la tête : conduit d'air, capteur de plateau, chariot. 0 = pas mesurée. | 0 mm | 0 – 200 |
| <a id="nozzle_flat"></a>**Dessous plat de la buse**<br>`nozzle_flat` | Diamètre de l'anneau plat autour du trou, à mesurer sur votre buse : il décide jusqu'où les passes courbes peuvent s'approcher d'un mur et de la pente possible. | 1 mm | 0.1 – 20 |
| <a id="z_acceleration"></a>**Accélération de Z**<br>`z_acceleration` | Limite de l'axe vertical dans le firmware : max_z_accel dans Klipper, M201 Z dans Marlin. Sert sur les surfaces courbes, où Z bouge avec la ligne. | 100 mm/s² | 1 – 50000 |

## Changements de filament

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="filament_system"></a>**Qui purge**<br>`filament_system` | Les volumes de purge sont imprimés sur la tour, ou donnés à la machine avec {flush_length}. | La tour de purge | La tour de purge, La machine (goulotte, bac), Personne : une buse par filament |
| <a id="change_time"></a>**Durée d'un changement**<br>`change_time` | Sert seulement à l'estimation du temps : mesurez-la sur votre machine. | 90 s | 0 – 3600 |
| <a id="standby_drop"></a>**Baisse des buses en attente**<br>`standby_drop` | Avec une buse par filament. 0 = elles restent chaudes. | 0 °C | 0 – 300 |

## Rétraction

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="retraction_length"></a>**Longueur**<br>`retraction_length` | Filament tiré en arrière avant un déplacement, contre les fils. Court avec un extrudeur direct, plus long avec un tube. | 0.8 mm | 0 – 100 |
| <a id="retraction_speed"></a>**Vitesse de rétraction**<br>`retraction_speed` | Vitesse du retrait. Trop rapide, elle use le filament. | 35 mm/s | 1 – 200 |
| <a id="deretraction_speed"></a>**Vitesse de réamorçage**<br>`deretraction_speed` | Vitesse de la poussée qui rend le filament. | 30 mm/s | 1 – 200 |
| <a id="retraction_min_travel"></a>**Déplacement min**<br>`retraction_min_travel` | Un déplacement plus court ne tire pas le filament. | 1.5 mm | 0 – 50 |
| <a id="z_hop"></a>**Saut en Z**<br>`z_hop` | La buse monte pendant les déplacements, pour ne pas heurter ce qui est imprimé. 0 = jamais. | 0.2 mm | 0 – 30 |
| <a id="wipe_distance"></a>**Distance d'essuyage**<br>`wipe_distance` | La buse revient le long de sa ligne pendant qu'elle tire le filament, et y laisse sa goutte. | 1 mm | 0 – 100 |
| <a id="z_hop_type"></a>**Forme du Z hop**<br>`z_hop_type` | En pente : montée au début du déplacement, descente verticale à la fin. Vertical aussi quand le déplacement est trop court pour la vitesse de l'axe Z. | Vertical | Vertical, En pente |
| <a id="restart_extra"></a>**Longueur ajoutée à la reprise**<br>`restart_extra` | Filament ajouté à la fin d'un déplacement avec rétraction. Augmentez-la quand les lignes commencent par un trou, baissez-la (même sous 0) quand elles commencent par une goutte. Réglez d'abord la température, la rétraction et la pressure advance. | 0 mm | -50 – 50 |
| <a id="restart_extra_from"></a>**Entière à partir d'un déplacement de**<br>`restart_extra_from` | Un déplacement plus court n'en reçoit que sa part : moitié de la distance, moitié de la longueur. 0 = toujours entière. | 0 mm | 0 – 500 |
| <a id="coast_volume"></a>**Arrêter de pousser avant la fin**<br>`coast_volume` | Volume laissé à la pression à la fin d'une ligne, avant un déplacement hors de la pièce. Jamais plus d'un quart de la ligne. Trop laisse un trou en fin de ligne. 0 = aucun. Souvent inutile avec la pressure advance. | 0 mm³ | 0 – 5000 |

## G-code

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="start_gcode"></a>**G-code de début**<br>`start_gcode` | Les réglages s'utilisent entre accolades, par ex. {nozzle_temperature_first}. | — |  |
| <a id="end_gcode"></a>**G-code de fin**<br>`end_gcode` | Après la dernière pièce : ventilateur et chauffes éteints, tête écartée. Lisez-le avant la première impression. | — |  |
| <a id="layer_gcode"></a>**Avant chaque couche**<br>`layer_gcode` | Variables : {layer_num} (à partir de 1) et {layer_z}. | — |  |
| <a id="change_gcode"></a>**Changement de filament**<br>`change_gcode` | Seulement avec plusieurs filaments. Variables : {next_slot} (à partir de 0), {next_number} (à partir de 1), {next_temperature}, {flush_length}, {flush_volume}, {layer_z}, {lift_z}, et les mêmes avec previous_. | — |  |
| <a id="initial_gcode"></a>**Premier filament d'une pièce**<br>`initial_gcode` | Seulement avec plusieurs filaments : au début de chaque pièce. | — |  |
| <a id="pause_gcode"></a>**Pause**<br>`pause_gcode` | Vide = PAUSE pour Klipper, M226 pour RepRapFirmware, M600 pour Smoothieware, M0 pour les autres. | — |  |
| <a id="gcode_language"></a>**Langage de ces G-codes**<br>`gcode_language` | Choisi tout seul quand l'imprimante est lue dans un fichier d'un autre slicer : {if …}, [nom] et leurs variables fonctionnent alors. | CeleauSlicer | CeleauSlicer, Bambu Studio, OrcaSlicer, PrusaSlicer |
| <a id="macro_values"></a>**Valeurs utilisées par ces G-codes**<br>`macro_values` | JSON : valeurs de l'autre slicer que ces G-codes demandent et qui n'existent pas ici. | — |  |
| <a id="progress_report"></a>**Progression envoyée à l'imprimante**<br>`progress_report` | Pour les écrans qui ne la calculent pas. Dans une série, elle couvre toutes les pièces du fichier. | Rien | Rien, Pourcentage et temps restant (M73), Pourcentage, temps restant et couche |
| <a id="gcode_replace"></a>**Remplacements**<br>`gcode_replace` | Un par ligne : ce qu'il faut trouver --> ce qu'il faut écrire. Entre barres obliques, c'est une expression régulière : /^M106 S(\d+)$/ --> M106 P1 S\1. Appliqué à tout le fichier de chaque plateau. | — |  |
| <a id="arc_fitting"></a>**Écrire des arcs (G2, G3)**<br>`arc_fitting` | Votre firmware doit les connaître : ARC_SUPPORT pour Marlin, une section [gcode_arcs] pour Klipper. Klipper les découpe en morceaux de 1 mm quand « resolution » n'y est pas écrit : plus grossier que sans arcs. Pas utilisé en vase spirale. | éteint |  |
| <a id="arc_tolerance"></a>**Écart au tracé réel**<br>`arc_tolerance` | Plus grand écart entre un arc et les lignes qu'il remplace. | 0.02 mm | 0.002 – 0.5 |

## Identité

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="bed_exclude"></a>**Zone où rien n'est imprimé**<br>`bed_exclude` | Coins en mm, par exemple 0x0,18x0,18x28,0x28. Vide = aucune. | — |  |
| <a id="plate_type"></a>**Nom du plateau amovible**<br>`plate_type` | Lu par le G-code de début de certaines imprimantes, par exemple Textured PEI Plate. | — |  |
| <a id="printer_model"></a>**Modèle**<br>`printer_model` | Écrit dans le fichier : une imprimante d'un autre modèle est alors refusée avant l'impression. | — |  |
| <a id="printer_model_id"></a>**Code du modèle**<br>`printer_model_id` | Bambu Lab seulement. | — |  |

## Alimentation

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="feed"></a>**La tête prend**<br>`feed` | Une vis se compte en mm³ par unité de E. | Filament | Filament, Des granulés, poussés par une vis |
| <a id="feed_diameter"></a>**Diamètre du filament**<br>`feed_diameter` | Taille pour laquelle la tête est faite : 1,75, 2,85… Un filament garde son propre diamètre mesuré s'il en est à moins de 10 % ; sinon celui-ci est utilisé. 0 = toujours celui du filament. | 0 mm | 0 – 20 |
| <a id="feed_volume"></a>**Matière par unité de E**<br>`feed_volume` | Granulés seulement : ce que la vis pousse quand on demande 1 mm au firmware. À mesurer avec « Peser ce que pousse la tête… ». 2,405 = comme un filament de 1,75 mm. 1 = le firmware compte en mm³. | 2.405 mm³ | 0.01 – 1000 |
