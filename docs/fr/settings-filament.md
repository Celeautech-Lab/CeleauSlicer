[Documentation](index.md) › Tous les réglages

# Réglages : Filament

Tous les réglages de cet onglet : ce qu'ils font, leur valeur de départ, leurs limites.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

## Matière

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="filament_type"></a>**Type**<br>`filament_type` | Écrit dans le G-code, et utilisé par les conseils et les avertissements. | — |  |
| <a id="filament_diameter"></a>**Diamètre**<br>`filament_diameter` | Mesurez-le à plusieurs endroits au pied à coulisse : 1 % d'erreur, c'est 2 % de plastique. | 1.75 mm | 0.5 – 20 |
| <a id="filament_density"></a>**Densité**<br>`filament_density` | Sert à la masse et au coût. Elle est sur la fiche du filament. | 1.24 g/cm³ | 0.1 – 20 |
| <a id="flow_ratio"></a>**Multiplicateur de débit**<br>`flow_ratio` | À calibrer pour chaque filament. Aussi pour un seul objet. | 1 | 0.5 – 1.5 |
| <a id="pressure_advance"></a>**Pressure advance**<br>`pressure_advance` | 0 = garde la valeur de l'imprimante. | 0 | 0 – 5 |
| <a id="max_volumetric_speed"></a>**Débit volumétrique max**<br>`max_volumetric_speed` | Chaque vitesse est réduite pour rester sous ce débit. 0 = sans limite. | 11 mm³/s | 0 – 5000 |

## Températures

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="nozzle_temperature_first"></a>**Buse, première couche**<br>`nozzle_temperature_first` | Souvent un peu plus chaude, pour mieux coller. | 215 °C | 0 – 500 |
| <a id="nozzle_temperature"></a>**Buse**<br>`nozzle_temperature` | Dans la plage écrite sur la bobine. Le banc de température trouve la meilleure. | 210 °C | 0 – 500 |
| <a id="bed_temperature_first"></a>**Plateau, première couche**<br>`bed_temperature_first` | La première couche colle mieux sur un plateau chaud. | 60 °C | 0 – 200 |
| <a id="bed_temperature"></a>**Plateau**<br>`bed_temperature` | Pour les autres couches. | 60 °C | 0 – 200 |
| <a id="release_temperature"></a>**Température de décollement**<br>`release_temperature` | Température du plateau à laquelle la pièce se décolle. Écrite par la variable {RELEASE_TEMP} de la transition. Aussi pour un seul objet. | 30 °C | 0 – 150 |

## Refroidissement

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="fan_min"></a>**Ventilation, couches normales**<br>`fan_min` | Pour les couches qui ont le temps de refroidir. | 60 % | 0 – 100 |
| <a id="fan_max"></a>**Ventilation, couches courtes**<br>`fan_max` | Pour les couches finies trop vite. | 100 % | 0 – 100 |
| <a id="fan_bridge"></a>**Ventilation, ponts et surplombs**<br>`fan_bridge` | Ce qui pend dans le vide doit figer vite. Faible pour l'ABS et l'ASA. | 100 % | 0 – 100 |
| <a id="fan_off_layers"></a>**Couches sans ventilation**<br>`fan_off_layers` | Les premières collent mieux sans vent. | 1 | 0 – 1000 |
| <a id="fan_layer_time"></a>**Pleine ventilation sous**<br>`fan_layer_time` | Une couche plus courte que cela reçoit plus de ventilateur, jusqu'à la valeur des couches courtes. | 30 s | 0 – 1000 |
| <a id="slow_layer_time"></a>**Durée min d'une couche**<br>`slow_layer_time` | Les couches plus courtes sont ralenties. | 8 s | 0 – 1000 |
| <a id="min_print_speed"></a>**Vitesse min**<br>`min_print_speed` | Une couche ralentie pour refroidir ne descend jamais sous cette vitesse. | 10 mm/s | 0.1 – 200 |

## Filament

| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="shrink_xy"></a>**Retrait en X et Y**<br>`shrink_xy` | Ce qui manque sur une barre de 100 mm, en mm. La barre doit être longue : une paroi trop épaisse ou un trou trop petit n'est pas du retrait. 0 = non corrigé. | 0 % | -5 – 10 |
| <a id="shrink_z"></a>**Retrait en Z**<br>`shrink_z` | Souvent plus faible qu'en X et Y : mesurez-le aussi. | 0 % | -5 – 10 |
