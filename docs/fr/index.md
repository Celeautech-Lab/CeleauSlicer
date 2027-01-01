# Documentation

Tout sur CeleauSlicer : des guides, une page par fonction, et tous les réglages.

> **Pas encore testé sur une imprimante.** Chaque page dit ce qui a vraiment été essayé. La liste : [Ce qui a vraiment été testé](status.md)

## Démarrer

| Page | Ce que c'est |
| --- | --- |
| [Ce qu'il sait faire](features.md) | La liste complète. Ce qui est expérimental, ou dans un plugin, a sa propre page. |
| [Installer, mettre à jour, supprimer](install.md) | Windows, macOS et Linux. Ni compte, ni droits d'administrateur. |
| [Première impression](first-print.md) | D'une fenêtre vide à une pièce sur le plateau, en six étapes. |
| [La fenêtre](window.md) | Ses pages, la souris, le clavier, et comment obtenir de l'aide partout. |
| [Mode simple](simple-mode.md) | Dites à quoi sert chaque pièce : le logiciel règle le reste, et dit pourquoi. |

## Préparer un plateau

| Page | Ce que c'est |
| --- | --- |
| [Modèles et plateaux](models.md) | Ajouter, placer, tourner, dimensionner, copier et couper les pièces. |
| [Pinceau et volumes](brush.md) | Dire à la main où vont les supports, la couture, les couleurs ou un autre remplissage. |
| [Où s'applique un réglage](settings-levels.md) | Le même réglage peut être donné à toute la série, à un plateau, ou à un objet. |
| [Profils](profiles.md) | Imprimantes, filaments, réglages d'impression et d'objet, gardés sous un nom et partagés dans un fichier. |
| [Plusieurs filaments dans une pièce](filaments.md) | Pour les changeurs de type AMS, les changeurs d'outils, ou les changements à la main. |
| [Aperçu](preview.md) | Ce que l'imprimante va vraiment faire, couche par couche. |
| [Bancs d'essai](benches.md) | Une pièce, ou une grille de carreaux, qui montre un réglage à plusieurs valeurs, chacune écrite en relief. |

## Imprimantes

| Page | Ce que c'est |
| --- | --- |
| [Décrire son imprimante](printer.md) | Aucune machine n'est préréglée. La vôtre se lit dans un fichier fait pour elle, ou se tape. |
| [Connecter une imprimante](connect.md) | Envoyer, lancer et suivre une impression depuis l'application, sur le réseau local. |

## Plusieurs impressions à la suite

| Page | Ce que c'est |
| --- | --- |
| [Imprimer en série](series.md) | Une liste de plateaux imprimés l'un après l'autre avec un seul G-code, et quelque chose qui retire les pièces entre les deux. |
| [Transition](transition.md) | Le G-code entre deux pièces : lever la buse, attendre que le plateau refroidisse, retirer la pièce, préparer la suivante. |
| [Planning et coûts](planning.md) | Quand chaque pièce sera finie, comment découper une longue série, et ce qu'elle coûte. |
| [Le fichier .celeau](celeau-file.md) | Un seul fichier contient toute la série, et la rouvre exactement comme elle était. |
| [G-code d'autres slicers](other-gcode.md) | Enchaîner des fichiers faits ailleurs : PrusaSlicer, OrcaSlicer, Bambu Studio, Cura. |

## Mode ingénieur

| Page | Ce que c'est |
| --- | --- |
| [Mode ingénieur](engineer.md) *(un plugin)* | La page Labo : éprouvettes pour une matière et résistance mesurée, plans d'expérience, historique de ce qui a été imprimé et essais faits sur de vraies pièces. |
| [Plans d'expériences](experiments.md) | Changer plusieurs réglages à la fois, et en apprendre plus avec moins d'impressions. |

## Plugins et IA

| Page | Ce que c'est |
| --- | --- |
| [Utiliser les plugins](use-plugins.md) | Ce qui ne sert qu'à certaines imprimantes, certains métiers ou certains goûts est éteint tant que vous ne l'allumez pas. |
| [Écrire un plugin](plugins.md) | Un fichier Python qui ajoute des réglages, du G-code, des avertissements, des boutons ou des pages. |
| [Imprimer en discutant avec une IA](assistant.md) | Dites ce qu'il vous faut : l'IA prépare le plateau, et lance l'impression quand vous dites oui. Éteint par défaut. |

## Bon à savoir

| Page | Ce que c'est |
| --- | --- |
| [Sécurité](safety.md) | Ce que ce logiciel vérifie, ce qu'il ne peut pas savoir, et comment essayer du nouveau sans casser une machine. |
| [Problèmes et messages](problems.md) | Ce que veut dire un message, et ce qu'on peut essayer. |
| [Ce qui a vraiment été testé](status.md) | La liste honnête : imprimé, simulé, ou seulement calculé. |
| [La page Réglages](options.md) | Apparence, coûts, séries, niveau de détail, IA, fichiers. |
| [Ligne de commande et sources](command-line.md) | Trancher sans la fenêtre, et lancer l'application depuis son code source. |

## Production en série

| Page | Ce que c'est |
| --- | --- |
| [Contrôle du plateau vide](bed_check.md) *(un plugin)* | Après chaque éjection, compare l'image de la caméra à un plateau vide. |
| [Épaisseur mini pour le tapis](belt_peel.md) *(un plugin)* | Sur un tapis, une pièce trop fine et trop souple s'enroule avec le tapis au lieu de se décoller. |
| [Bobines (Spoolman)](spoolman.md) *(un plugin)* | Relie chaque filament à une bobine de votre serveur Spoolman : prévient quand la bobine est trop courte pour la série, et décompte ce que chaque impression a utilisé. |
| [Rangement serré](nest.md) *(un plugin)* | Emboîte les pièces dans les creux les unes des autres et les tourne, d'après leur vrai contour et non un rectangle : plus de pièces par plateau. |
| [File d'impression](print_queue.md) *(un plugin)* | Des fichiers qui partent l'un après l'autre, sur une ou plusieurs imprimantes, tout de suite ou à partir d'une heure donnée. |
| [Copies empilées](stack.md) *(un plugin)* | Imprime des pièces plates les unes sur les autres, avec une couche vide entre elles, à séparer ensuite : tout un lot sans éjection. |
| [Durées réelles](true_times.md) | Compare chaque impression finie à son estimation, puis corrige les durées de cette imprimante : aperçu, planning, fin prévue. |
| [Peser les pièces](weigh_parts.md) *(un plugin)* | Compare la masse des pièces imprimées avec celle prévue : corrige le débit, et montre une dérive ou une pièce ratée dans une série. |
| [Balances](scales.md) *(un plugin)* | Autant de balances que vous voulez sur une imprimante Klipper : pièces éjectées, granulés, chutes de purge, bobine ou autre, chacune avec sa description, ses limites d'avertissement et d'erreur, sa courbe. |
| [Usure du plateau](bed_wear.md) *(un plugin)* | Carte des endroits du plateau déjà utilisés par vos impressions. |
| [Objets l'un après l'autre](one_by_one.md) | Termine chaque objet du plateau avant le suivant : un raté ne perd que l'objet en cours, et pas de fils entre les pièces. |
| [Journal d'impression](print_log.md) *(un plugin)* | Garde chaque impression suivie ici : date, imprimante, fichier, résultat, durée, filament et coût. |
| [Gagner du temps et de la matière](what_if.md) | Tranche vraiment votre plateau en changeant un réglage à la fois, et montre le temps et le plastique gagnés, sur le plateau et sur toute la série, avec ce que cela coûte en qualité. |
| [Abandonner un objet en cours d'impression](skip_object.md) *(un plugin)* | Un objet s'est décollé ? |
| [Éjection par la tête d'impression](push_off.md) *(un plugin)* | Écrit la transition qui refroidit le plateau, puis pousse les pièces vers l'avant avec la buse : une série sans tapis ni matériel ajouté, sur une Bambu Lab, une Prusa ou une Klipper. |
| [Reprendre une impression ratée](resume_print.md) | À partir de la hauteur déjà imprimée, mesurée au pied à coulisse : fait un G-code qui continue sur place, ou un plateau avec seulement le haut manquant, à coller. |
| [À la fin d'une impression](after_print.md) *(un plugin)* | Un message sur l'ordinateur, la lumière d'une Bambu Lab éteinte, une commande envoyée à une Klipper. |

## Qualité d'impression

| Page | Ce que c'est |
| --- | --- |
| [Contrôle avant impression](print_check.md) | Après le tranchage, liste ce qui rate souvent avec sa hauteur : un îlot qui commence dans le vide, un grand surplomb sans support, une pièce haute sur une petite base. |
| [Réglages d'une matière](material_own.md) | Laisse un profil de filament décider de n'importe quel réglage de rétraction ou d'impression : une matière souple rétracte moins, une matière lente s'imprime plus lentement. |
| [Hauteur de couche dessinée à la main](drawn_layers.md) | Dessinez l'épaisseur des couches à chaque hauteur d'un objet : fines là où ça se voit, épaisses ailleurs. |
| [Petits contours plus lents](small_walls.md) | Sur un petit cercle, le plastique est tiré vers l'intérieur et n'a pas le temps de refroidir : les trous sortent trop petits et ovales. |
| [Couture en biseau](scarf.md) | Sur les parois rondes et lisses, la ligne commence en montant depuis rien et finit en s'amincissant sur son propre début : plus de trait vertical au toucher. |
| [Retrait de la matière](shrinkage.md) | Imprime la pièce plus grande de ce que la matière perd en refroidissant. |
| [Ralentissement progressif des surplombs](overhang_steps.md) | Vitesse et ventilation suivent la part de la ligne qui dépasse, par quarts, entre celles de la paroi et celles d'un surplomb. |
| [Trous à la cote](holes.md) | Agrandit les trous seuls, sans toucher l'extérieur de la pièce, et seulement jusqu'au diamètre choisi. |
| [Hauteur exacte](exact_height.md) *(un plugin)* | Une pièce de 10,1 mm sort à 10,1 mm, pas 10,0 ni 10,2 : les quatre dernières couches se partagent l'écart. |
| [Surfaces supérieures courbes (non planaire)](curved_tops.md) *(un plugin)* | Sur les pentes douces, les dernières passes suivent la forme de la pièce au lieu d'être en escalier. |
| [Z hop en pente](zhop_ramp.md) *(un plugin)* | La buse monte en se déplaçant au lieu de s'élever sur place : moins de gouttes, et moins de temps perdu avec un axe Z lent. |
| [Longueur ajoutée après une rétraction](restart_extra.md) *(un plugin)* | Pousse un peu plus de filament qu'il n'en a été retiré, pour remplacer ce qui a coulé pendant le déplacement : lignes qui commencent par un trou, surtout avec une grosse buse. |
| [Arrêt anticipé en fin de ligne](coast.md) *(un plugin)* | Arrête l'extrudeur un peu avant la fin d'une ligne quand la tête part ensuite ailleurs : la pression restée dans la buse finit la ligne au lieu de couler pendant le déplacement. |
| [Changements de débit progressifs](even_flow.md) *(un plugin)* | Entre une ligne rapide et une lente tracées sans arrêt, la rapide ralentit peu à peu : ni bourrelet ni creux à leur jonction. |
| [Ralentir quand la pièce monte](tall_slow.md) *(un plugin)* | Au-dessus d'une hauteur choisie, vitesses et accélérations baissent peu à peu. |
| [Couches de deux couleurs en alternance](mix_filaments.md) *(un plugin)* | Alterne les couches de deux filaments dans un objet : de loin, l'œil voit une couleur entre les deux. |

## Solidité, supports et adhérence

| Page | Ce que c'est |
| --- | --- |
| [Couches en briques](brick.md) *(un plugin)* | Une paroi intérieure sur deux est décalée d'une demi-couche vers le haut, comme des briques : les joints entre couches ne sont plus alignés. |
| [Réglages par hauteur](height_ranges.md) | Donne à un objet d'autres réglages entre deux hauteurs : plus de parois autour d'une vis, un pied plus dense, plus lent en haut. |
| [Zone de réglages](settings_zone.md) | Un cube, un cylindre ou une sphère qui donne d'autres réglages à la pièce qu'il traverse : plus de parois autour d'une vis, un coin plus lent. |
| [Remplissage plus dense près des surfaces](dense_skin.md) *(un plugin)* | Un remplissage léger au milieu, plus dense le long des parois ou sous les faces supérieures : une pièce fléchie travaille surtout près de sa peau, et un toit a besoin d'appuis juste dessous. |
| [Remplissage seulement sous les plafonds](tree_infill.md) | Des branches partent des parois, seulement là où une face supérieure a besoin d'appui ; le reste est creux. |
| [Remplissage toutes les deux couches ou plus](thick_infill.md) *(un plugin)* | Couches fines pour les parois, épaisses pour le remplissage : il est imprimé une fois pour deux couches ou plus, avec autant de plastique. |
| [Bordure aux coins seulement](brim_ears.md) | Une pièce se décolle par ses coins : un disque sur chacun tient presque aussi bien qu'une bordure entière, et se nettoie plus vite. |
| [Paravent](draft_shield.md) *(un plugin)* | La jupe monte avec les pièces et garde l'air chaud autour : moins de décollement et de fissures en ABS ou en ASA sur une imprimante ouverte. |
| [Pas de support sous les ponts](bare_bridges.md) | Laisse sans support les portées tenues aux deux bouts, jusqu'à une longueur choisie. |
| [Surplombs en arcs, sans support](arc_overhangs.md) *(un plugin)* | Imprime sans aucun support un surplomb plat tenu d'un seul côté : chaque fil est un arc qui s'appuie sur le précédent. |
| [Imbrication de deux matières](interlock.md) *(un plugin)* | Deux matières qui ne collent pas ensemble tiennent par leur forme : autour de leur frontière, des barres de l'une croisent des barres de l'autre, dans la pièce. |
| [Raft](raft.md) | Imprime quelques couches larges sous les pièces et leurs supports, à décoller ensuite : pour un plateau pas plan, un petit pied ou une matière qui se soulève. |

## Créer et modifier des pièces

| Page | Ce que c'est |
| --- | --- |
| [Essayer seulement cette zone](try_zone.md) *(un plugin)* | Découpe un bloc de la pièce, un filetage, un clip, un surplomb, et le met seul sur un nouveau plateau avec les mêmes réglages : quelques minutes au lieu d'une impression perdue. |
| [Pause pour insert](inserts.md) *(un plugin)* | Trouve les logements que l'impression va refermer et met en pause juste avant : posez un écrou, un aimant ou un roulement, puis reprenez. |
| [Pièces plus grandes que le plateau](fit_bed.md) | Quand une pièce ne rentre pas sur le plateau, propose de la tourner, de la réduire, ou de la découper en morceaux avec des plots de centrage. |
| [Découpe avec assemblage](cut_joints.md) | Coupe un objet selon un plan incliné et ajoute des tenons, des goujons, des clips, des trous ou une queue d'aronde pour le remonter. |
| [Simplification du maillage](simplify.md) *(un plugin)* | Enlève les triangles qui ne changent rien à l'échelle d'une impression : les scans et les STL très fins se tranchent plus vite et font des projets plus légers. |
| [Texte et série personnalisée](lettering.md) | Grave un texte sur le dessus d'une pièce, ou le met en relief, avec n'importe quelle police de l'ordinateur. |
| [Logo sur une pièce](logo.md) | Grave le logo d'un client sur le dessus d'une pièce, ou le met en relief, à partir d'un fichier SVG, PNG ou JPEG. |
| [Photo en pièce](photo.md) *(un plugin)* | Transforme une photo en lithophanie, une plaque fine qui montre l'image avec une lumière derrière, ou en relief. |

## Imprimantes et usage courant

| Page | Ce que c'est |
| --- | --- |
| [Régler mon imprimante](tune_printer.md) | Sept petits plateaux de test dans le bon ordre : imprimez-en un, dites lequel est le meilleur, la valeur va dans les profils. |
| [Réglages d'un autre slicer](foreign_settings.md) | Ouvre un G-code, un projet 3MF ou un profil exporté de Bambu Studio, OrcaSlicer, Creality Print ou PrusaSlicer, et fait des profils de ses réglages d'impression et de filament. |
| [Mesurer](measure.md) | Cliquez un trou pour son diamètre, deux faces pour l'écart entre elles, deux trous pour l'entraxe. |
| [Seulement les réglages modifiés](only_changed.md) | Un bouton à côté de la recherche montre seulement ce que vous avez modifié, dans tous les onglets à la fois. |
| [Plateaux ronds et autres origines](bed_shape.md) | Deltas, et machines dont le 0, 0 n'est pas dans le coin avant gauche du plateau, comme les FlashForge. |
| [Commande de Klipper](klipper_control.md) *(un plugin)* | Températures avec leurs courbes, déplacements, ventilateurs, vitesse et débit, macros, console et fichiers d'une imprimante Klipper. |
| [Autres diamètres de filament et têtes à granulés](feed.md) | Filament de 1,75 mm, de 2,85 mm ou de tout autre diamètre, ou vis alimentée en granulés, dont le débit se compte en mm³ par unité de E. |
| [Tranchage en arrière-plan](background.md) *(un plugin)* | Tranche le plateau deux secondes après votre dernier changement : l'aperçu, la durée et le coût sont prêts quand vous les ouvrez. |
| [Planéité du plateau](bed_mesh.md) *(un plugin)* | Montre le dernier palpage d'une imprimante Klipper en couleurs de relief, avec ses points haut et bas : le plateau est-il droit, incliné ou voilé ? |
| [Remplacements et scripts après le tranchage](gcode_steps.md) *(un plugin)* | Remplace des textes dans le G-code, écrits dans les réglages de l'imprimante ; puis lance vos propres programmes sur chaque fichier enregistré ou envoyé. |
| [Arcs dans le G-code (G2, G3)](arcs.md) | Écrit les courbes sous forme d'arcs : un fichier bien plus petit, qu'une liaison lente ou une vieille carte suit sans s'arrêter. |
| [G-code binaire (.bgcode)](binary_gcode.md) | Enregistre un plateau ou une série en .bgcode, plusieurs fois plus petit : une Prusa MINI, MK4, XL ou CORE One le reçoit plus vite. |

## Tous les réglages

| Page | Ce que c'est |
| --- | --- |
| [Réglages : Qualité](settings-quality.md) | Tous les réglages de cet onglet : ce qu'ils font, leur valeur de départ, leurs limites. |
| [Réglages : Solidité](settings-strength.md) | Tous les réglages de cet onglet : ce qu'ils font, leur valeur de départ, leurs limites. |
| [Réglages : Support](settings-support.md) | Tous les réglages de cet onglet : ce qu'ils font, leur valeur de départ, leurs limites. |
| [Réglages : Vitesse](settings-speed.md) | Tous les réglages de cet onglet : ce qu'ils font, leur valeur de départ, leurs limites. |
| [Réglages : Spécial](settings-special.md) | Tous les réglages de cet onglet : ce qu'ils font, leur valeur de départ, leurs limites. |
| [Réglages : Several filaments](settings-multi.md) | Tous les réglages de cet onglet : ce qu'ils font, leur valeur de départ, leurs limites. |
| [Réglages : Filament](settings-filament.md) | Tous les réglages de cet onglet : ce qu'ils font, leur valeur de départ, leurs limites. |
| [Réglages : Imprimante](settings-printer.md) | Tous les réglages de cet onglet : ce qu'ils font, leur valeur de départ, leurs limites. |
| [Réglages : Éjection](settings-ejection.md) | Tous les réglages de cet onglet : ce qu'ils font, leur valeur de départ, leurs limites. |
