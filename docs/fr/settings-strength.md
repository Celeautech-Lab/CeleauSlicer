[Documentation](index.md) › Tous les réglages

# Réglages : Solidité

Tous les réglages de cet onglet : ce qu'ils font, leur valeur de départ, leurs limites.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

## Parois

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="wall_count"></a>**Nombre de parois**<br>`wall_count` | Lignes autour de la pièce. La solidité vient d'elles plus que du remplissage. Aussi pour un seul objet. | 3 | 0 – 100 |
| <a id="wall_order"></a>**Ordre des parois**<br>`wall_order` | Externe d'abord : cotes plus proches du modèle. Interne d'abord : meilleurs surplombs. Aussi pour un seul objet. | Internes puis externe | Internes puis externe, Externe puis internes |
| <a id="thin_walls"></a>**Imprimer les parois fines**<br>`thin_walls` | Une seule ligne de largeur variable là où deux parois ne tiennent pas. Aussi pour un seul objet. | allumé |  |
| <a id="adaptive_walls"></a>**Parois à largeur variable**<br>`adaptive_walls` | Les parois face à face se partagent l'épaisseur restante au lieu de laisser un vide ou de se chevaucher. Aussi pour un seul objet. | allumé |  |
| <a id="gap_fill"></a>**Combler les vides entre parois**<br>`gap_fill` | Une ligne fine ferme ce qui reste entre deux parois. Aussi pour un seul objet. | allumé |  |
| <a id="avoid_crossing_walls"></a>**Déplacements dans la pièce**<br>`avoid_crossing_walls` | Les déplacements contournent les trous au lieu de traverser les parois : moins de fils, moins de rétractions. Aussi pour un seul objet. | allumé |  |
| <a id="detect_overhangs"></a>**Ralentir en surplomb**<br>`detect_overhangs` | Les parois qui pendent dans le vide prennent la vitesse et le ventilateur des surplombs. Aussi pour un seul objet. | allumé |  |
| <a id="brick_layers"></a>**Parois posées en briques**<br>`brick_layers` | Fait pour mieux résister entre les couches : mesurez-le sur votre machine, avec et sans. Les parois sont imprimées en deux passes, un peu plus lentement. Des brevets sont discutés autour de ce motif, surtout aux États-Unis : vérifiez avant d'y vendre des pièces faites ainsi. Aussi pour un seul objet. | éteint |  |
| <a id="overhang_gradual"></a>**Surplombs : ralentissement progressif**<br>`overhang_gradual` | Un quart de la ligne dans le vide : un tiers du chemin vers la vitesse et la ventilation des surplombs. La moitié : deux tiers. Plus : tout le chemin. Aussi pour un seul objet. | éteint |  |

## Dessus et dessous

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="top_layers"></a>**Couches du dessus**<br>`top_layers` | Couches fermées sur le dessus. Trop peu laissent voir le remplissage. Aussi pour un seul objet. | 5 | 0 – 1000 |
| <a id="top_thickness"></a>**Épaisseur min du dessus**<br>`top_thickness` | Des couches sont ajoutées si le dessus est plus fin que cela. Aussi pour un seul objet. | 0.8 mm | 0 – 100 |
| <a id="top_pattern"></a>**Motif du dessus**<br>`top_pattern` | Dans l'ordre : chaque ligne est tracée après sa voisine, toujours depuis le même côté. La surface brille partout de la même façon. Aussi pour un seul objet. | Zigzag | Zigzag, Zigzag, dans l'ordre, Lignes, dans l'ordre, Lignes alignées, Concentrique, Courbe de Hilbert, Spirale, Étoile à huit branches |
| <a id="bottom_pattern"></a>**Motif de la première couche**<br>`bottom_pattern` | Dessin de la face posée sur le plateau. Aussi pour un seul objet. | Zigzag | Zigzag, Zigzag, dans l'ordre, Lignes, dans l'ordre, Lignes alignées, Concentrique, Courbe de Hilbert, Spirale, Étoile à huit branches |
| <a id="bottom_layers"></a>**Couches du dessous**<br>`bottom_layers` | Couches fermées en bas. Aussi pour un seul objet. | 4 | 0 – 1000 |
| <a id="bottom_thickness"></a>**Épaisseur min du dessous**<br>`bottom_thickness` | Des couches sont ajoutées si le dessous est plus fin que cela. Aussi pour un seul objet. | 0 mm | 0 – 100 |

## Remplissage

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="infill_density"></a>**Densité de remplissage**<br>`infill_density` | Part de plastique à l'intérieur. 15 % convient à la plupart des pièces ; au-delà de 40 %, des parois en plus apportent davantage. Aussi pour un seul objet. | 15 % | 0 – 100 |
| <a id="infill_pattern"></a>**Motif de remplissage**<br>`infill_pattern` | Les deux motifs cubiques qui se densifient ont la densité choisie près des surfaces, et jusqu'à quatre fois moins au milieu. Aussi pour un seul objet. | Gyroïde | Gyroïde, Grille, Triangles, Cubique, Rectiligne, Lignes alignées, Étoiles, Nid d'abeille, Cubique, plus dense près des surfaces, Cubique, plus dense sous les dessus, Schwarz P, Schwarz D, Concentrique, Courbe de Hilbert, Spirale, Étoile à huit branches |
| <a id="infill_angle"></a>**Angle du remplissage**<br>`infill_angle` | Direction des lignes du remplissage. Aussi pour un seul objet. | 45 ° | 0 – 180 |
| <a id="infill_overlap"></a>**Recouvrement remplissage / paroi**<br>`infill_overlap` | De combien le remplissage entre dans les parois, pour que les deux tiennent ensemble. Trop se voit dehors. Aussi pour un seul objet. | 15 % | 0 – 60 |
| <a id="tree_infill"></a>**Seulement sous les plafonds**<br>`tree_infill` | La densité règle alors l'écart entre les branches sous une face supérieure. La pièce est presque creuse : à éviter si elle porte une charge. Aussi pour un seul objet. | éteint |  |
| <a id="tree_infill_angle"></a>**Inclinaison des branches**<br>`tree_infill_angle` | De combien chaque couche peut dépasser de celle du dessous. Plus haut économise plus, plus bas est plus sûr. Aussi pour un seul objet. | 40 ° | 5 – 60 |
| <a id="infill_every"></a>**Imprimé toutes les**<br>`infill_every` | 2 : le remplissage de deux couches en un passage, deux fois plus épais. Parois, dessus et dessous gardent leurs couches. Aussi pour un seul objet. | 1 couches | 1 – 10 |
| <a id="infill_thickest"></a>**Ligne de remplissage la plus épaisse**<br>`infill_thickest` | Au-dessus de 80 %, une ligne est à peine écrasée sur celle du dessous et tient moins bien. Le nombre de couches est réduit pour rester en dessous. Aussi pour un seul objet. | 80 % de la buse | 30 – 100 |

## Remplissage plus dense près des surfaces

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="dense_walls"></a>**Le long des parois, sur**<br>`dense_walls` | Largeur de la bande plus dense. 0 = aucune. Aussi pour un seul objet. | 0 mm | 0 – 500 |
| <a id="dense_top"></a>**Sous les faces supérieures, sur**<br>`dense_top` | Hauteur de la zone plus dense. 0 = aucune. Aussi pour un seul objet. | 0 mm | 0 – 500 |
| <a id="dense_density"></a>**Densité à cet endroit**<br>`dense_density` | Le double ou le triple de la densité normale garde les lignes alignées, sauf avec le gyroïde. Aussi pour un seul objet. | 30 % | 1 – 100 |
