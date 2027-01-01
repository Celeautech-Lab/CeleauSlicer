[Documentation](index.md) › Bon à savoir

# Ce qui a vraiment été testé

La liste honnête : imprimé, simulé, ou seulement calculé.

## Testé sur une imprimante

Imprimé sur une vraie machine.

Rien pour l'instant.

## Testé sur l'ordinateur

Rien à imprimer ici : vérifié par des tests automatiques.

- [La fenêtre](window.md)
- [Modèles et plateaux](models.md)
- [Où s'applique un réglage](settings-levels.md)
- [Profils](profiles.md)
- [Planning et coûts](planning.md)
- [Le fichier .celeau](celeau-file.md)
- [La page Réglages](options.md)
- [Ligne de commande et sources](command-line.md)
- [Simplification du maillage](simplify.md)
- [Réglages d'un autre slicer](foreign_settings.md)
- [Mesurer](measure.md)
- [Seulement les réglages modifiés](only_changed.md)
- [Tranchage en arrière-plan](background.md)

## Testé sur Windows

Essayé à la main sur Windows 11. Les versions Linux et macOS n'ont été vérifiées que par des tests automatiques, jamais sur un vrai ordinateur.

- [Installer, mettre à jour, supprimer](install.md)
- [Utiliser les plugins](use-plugins.md)
- [Écrire un plugin](plugins.md)

## Testé en partie

Essayé avec Claude pour ordinateur sur Windows, de la demande au G-code. Le lancement d'une impression : seulement sur des imprimantes simulées. ChatGPT et Gemini : pas essayés.

- [Imprimer en discutant avec une IA](assistant.md)

## Jamais imprimé

Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

- [Première impression](first-print.md)
- [Mode simple](simple-mode.md)
- [Pinceau et volumes](brush.md)
- [Plusieurs filaments dans une pièce](filaments.md)
- [Aperçu](preview.md)
- [Bancs d'essai](benches.md)
- [Décrire son imprimante](printer.md)
- [Imprimer en série](series.md)
- [Transition](transition.md)
- [G-code d'autres slicers](other-gcode.md)
- [Épaisseur mini pour le tapis](belt_peel.md)
- [Rangement serré](nest.md)
- [Copies empilées](stack.md)
- [Usure du plateau](bed_wear.md)
- [Objets l'un après l'autre](one_by_one.md)
- [Gagner du temps et de la matière](what_if.md)
- [Éjection par la tête d'impression](push_off.md)
- [Reprendre une impression ratée](resume_print.md)
- [Contrôle avant impression](print_check.md)
- [Réglages d'une matière](material_own.md)
- [Hauteur de couche dessinée à la main](drawn_layers.md)
- [Petits contours plus lents](small_walls.md)
- [Couture en biseau](scarf.md)
- [Ralentissement progressif des surplombs](overhang_steps.md)
- [Hauteur exacte](exact_height.md)
- [Surfaces supérieures courbes (non planaire)](curved_tops.md)
- [Z hop en pente](zhop_ramp.md)
- [Longueur ajoutée après une rétraction](restart_extra.md)
- [Arrêt anticipé en fin de ligne](coast.md)
- [Changements de débit progressifs](even_flow.md)
- [Ralentir quand la pièce monte](tall_slow.md)
- [Couches de deux couleurs en alternance](mix_filaments.md)
- [Couches en briques](brick.md)
- [Réglages par hauteur](height_ranges.md)
- [Zone de réglages](settings_zone.md)
- [Remplissage plus dense près des surfaces](dense_skin.md)
- [Remplissage seulement sous les plafonds](tree_infill.md)
- [Remplissage toutes les deux couches ou plus](thick_infill.md)
- [Bordure aux coins seulement](brim_ears.md)
- [Paravent](draft_shield.md)
- [Pas de support sous les ponts](bare_bridges.md)
- [Surplombs en arcs, sans support](arc_overhangs.md)
- [Imbrication de deux matières](interlock.md)
- [Raft](raft.md)
- [Essayer seulement cette zone](try_zone.md)
- [Pause pour insert](inserts.md)
- [Pièces plus grandes que le plateau](fit_bed.md)
- [Découpe avec assemblage](cut_joints.md)
- [Texte et série personnalisée](lettering.md)
- [Logo sur une pièce](logo.md)
- [Photo en pièce](photo.md)
- [Régler mon imprimante](tune_printer.md)
- [Plateaux ronds et autres origines](bed_shape.md)
- [Autres diamètres de filament et têtes à granulés](feed.md)
- [Remplacements et scripts après le tranchage](gcode_steps.md)
- [Arcs dans le G-code (G2, G3)](arcs.md)
- [G-code binaire (.bgcode)](binary_gcode.md)
- [Réglages : Qualité](settings-quality.md)
- [Réglages : Solidité](settings-strength.md)
- [Réglages : Support](settings-support.md)
- [Réglages : Vitesse](settings-speed.md)
- [Réglages : Spécial](settings-special.md)
- [Réglages : Several filaments](settings-multi.md)
- [Réglages : Filament](settings-filament.md)
- [Réglages : Imprimante](settings-printer.md)
- [Réglages : Éjection](settings-ejection.md)

## Pas testé sur une vraie imprimante

Essayé seulement avec des imprimantes simulées.

- [Connecter une imprimante](connect.md)
- [Bobines (Spoolman)](spoolman.md)
- [File d'impression](print_queue.md)
- [Durées réelles](true_times.md)
- [Balances](scales.md)
- [Journal d'impression](print_log.md)
- [Abandonner un objet en cours d'impression](skip_object.md)
- [À la fin d'une impression](after_print.md)
- [Commande de Klipper](klipper_control.md)
- [Planéité du plateau](bed_mesh.md)

## Pas testé avec une vraie caméra

Essayé seulement avec des images fabriquées et une imprimante simulée.

- [Contrôle du plateau vide](bed_check.md)

## Pas testé avec des pièces imprimées

Le calcul est vérifié par des tests automatiques. Aucune pièce imprimée n'a été mesurée.

- [Peser les pièces](weigh_parts.md)
- [Retrait de la matière](shrinkage.md)
- [Trous à la cote](holes.md)

## Pas testé avec de vraies éprouvettes

Les statistiques ont été comparées à statsmodels et SciPy. Aucune éprouvette n'a été imprimée ni cassée.

- [Mode ingénieur](engineer.md)
- [Plans d'expériences](experiments.md)
