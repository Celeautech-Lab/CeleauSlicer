[Documentation](index.md) › Tous les réglages

# Réglages : Vitesse

Tous les réglages de cet onglet : ce qu'ils font, leur valeur de départ, leurs limites.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

## Vitesses

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="first_layer_speed"></a>**Première couche**<br>`first_layer_speed` | Lente : la première couche doit coller. | 25 mm/s | 1 – 1000 |
| <a id="outer_wall_speed"></a>**Paroi externe**<br>`outer_wall_speed` | Celle qui se voit : plus lente, elle est plus propre. Aussi pour un seul objet. | 50 mm/s | 1 – 1000 |
| <a id="inner_wall_speed"></a>**Parois internes**<br>`inner_wall_speed` | Parois qui ne se voient pas. Aussi pour un seul objet. | 80 mm/s | 1 – 1000 |
| <a id="infill_speed"></a>**Remplissage**<br>`infill_speed` | Remplissage entre les parois. La limite de débit du filament peut la baisser. Aussi pour un seul objet. | 100 mm/s | 1 – 1000 |
| <a id="solid_infill_speed"></a>**Remplissage plein**<br>`solid_infill_speed` | Couches fermées à l'intérieur de la pièce. Aussi pour un seul objet. | 80 mm/s | 1 – 1000 |
| <a id="top_surface_speed"></a>**Surface supérieure**<br>`top_surface_speed` | Dernière couche des dessus plats. Aussi pour un seul objet. | 45 mm/s | 1 – 1000 |
| <a id="bridge_speed"></a>**Ponts**<br>`bridge_speed` | Fils tendus entre deux appuis. Aussi pour un seul objet. | 25 mm/s | 1 – 1000 |
| <a id="overhang_speed"></a>**Parois en surplomb**<br>`overhang_speed` | Parois qui pendent dans le vide. Aussi pour un seul objet. | 20 mm/s | 1 – 1000 |
| <a id="gap_fill_speed"></a>**Comblement**<br>`gap_fill_speed` | Lignes fines entre deux parois. Aussi pour un seul objet. | 35 mm/s | 1 – 1000 |
| <a id="support_speed"></a>**Support**<br>`support_speed` | Supports, sauf leurs couches plus denses. Aussi pour un seul objet. | 80 mm/s | 1 – 1000 |
| <a id="support_interface_speed"></a>**Interface de support**<br>`support_interface_speed` | Couches plus denses juste sous la pièce. Aussi pour un seul objet. | 50 mm/s | 1 – 1000 |
| <a id="ironing_speed"></a>**Lissage**<br>`ironing_speed` | Passages qui lissent les dessus plats. Aussi pour un seul objet. | 20 mm/s | 1 – 1000 |
| <a id="travel_speed"></a>**Déplacement**<br>`travel_speed` | Mouvements sans imprimer. | 150 mm/s | 1 – 2000 |
| <a id="travel_speed_z"></a>**Déplacement vertical**<br>`travel_speed_z` | Mouvements de l'axe Z. Jamais au-delà de ce que votre vis accepte. | 10 mm/s | 0.5 – 200 |
| <a id="small_speed"></a>**Petits contours**<br>`small_speed` | Part de la vitesse des parois gardée sur les petits contours. 100 = pas ralenti ; 50 est un bon départ. Aussi pour un seul objet. | 100 % | 5 – 100 |
| <a id="small_radius"></a>**Petits contours jusqu'à un rayon de**<br>`small_radius` | Les trous et les pions sous ce rayon sont imprimés plus lentement. Aussi pour un seul objet. | 6.5 mm | 0 – 100 |

## Accélération

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="default_acceleration"></a>**Par défaut**<br>`default_acceleration` | Utilisée quand aucune autre n'est donnée. Trop haute, les parois ondulent après les angles. | 1500 mm/s² | 10 – 100000 |
| <a id="outer_wall_acceleration"></a>**Paroi externe**<br>`outer_wall_acceleration` | 0 = accélération par défaut. | 1000 mm/s² | 0 – 100000 |
| <a id="top_surface_acceleration"></a>**Surface supérieure**<br>`top_surface_acceleration` | 0 = accélération par défaut. | 1000 mm/s² | 0 – 100000 |
| <a id="bridge_acceleration"></a>**Ponts**<br>`bridge_acceleration` | 0 = accélération par défaut. | 1000 mm/s² | 0 – 100000 |
| <a id="first_layer_acceleration"></a>**Première couche**<br>`first_layer_acceleration` | 0 = accélération par défaut. | 500 mm/s² | 0 – 100000 |
| <a id="travel_acceleration"></a>**Déplacement**<br>`travel_acceleration` | Pour les mouvements sans imprimer. | 2000 mm/s² | 10 – 100000 |

## Débit

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="flow_change"></a>**Changement de débit maximal**<br>`flow_change` | 0 = aucune limite. Plus la valeur est basse, plus le ralentissement est long : partez haut et baissez jusqu'à ce que le bourrelet après les angles disparaisse. Avec la pressure advance, laissez 0. | 0 mm³/s² | 0 – 10000 |

## Pièces hautes

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="tall_from"></a>**Ralentir à partir de**<br>`tall_from` | 0 = jamais. Vitesses et accélérations baissent à partir de cette hauteur. | 0 mm | 0 – 5000 |
| <a id="tall_full"></a>**Au plus lent à**<br>`tall_full` | Hauteur où la vitesse la plus basse est atteinte. | 250 mm | 0 – 5000 |
| <a id="tall_percent"></a>**Vitesse la plus basse**<br>`tall_percent` | Part des vitesses et accélérations normales gardée à cette hauteur. | 50 % | 5 – 100 |
