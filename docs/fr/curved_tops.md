<!-- words: non planaire courbe dessus lisse pente -->
[Documentation](index.md) › Qualité d'impression

# Surfaces supérieures courbes (non planaire)

Sur les pentes douces, les dernières passes suivent la forme de la pièce au lieu d'être en escalier. Demande une buse bien dégagée, à mesurer d'abord : beaucoup de têtes ne le permettent pas. Dans les modes spéciaux.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Un plugin : éteint tant que vous ne l'allumez pas dans la page Plugins.*

![Trajectoires de la même pièce, éclairées de côté](../../media/curved.png)

## Comment faire

1. Mesurez votre buse, et tapez les valeurs dans les réglages de l'imprimante, groupe **Machine** : **Angle libre autour de la buse**, **Hauteur libre autour de la buse**, **Dessous plat de la buse**.
2. Onglet **Spécial** : allumez **Suivre la pente des surfaces supérieures**.
3. Tranchez, et regardez l'aperçu : les dernières nappes suivent la forme. L'aperçu dit pourquoi quand elles ne la suivent pas.
4. **Faites les premières impressions à côté de l'arrêt d'urgence.**

Le trajet est prévu pour tenir la buse à l'écart de ce qui est plus haut, puis le trajet fini est revérifié avec le cône de la buse. S'ils devaient se toucher, tout le plateau reste plat.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="curved_tops"></a>**Suivre la pente des surfaces supérieures**<br>`curved_tops` | Pas pour toutes les imprimantes : entrez d'abord le dégagement de votre buse dans les réglages de l'imprimante. La buse redescend entre des choses déjà imprimées : restez à côté pour les premières impressions. | éteint |  |
| <a id="curved_sheets"></a>**Passes courbes**<br>`curved_sheets` | Nombre de passes qui suivent la surface. Elles comptent parmi les couches du dessus ; deux couches plates au moins les portent. | 2 | 1 – 8 |
| <a id="curved_slope"></a>**Pente maximale suivie**<br>`curved_slope` | Jamais plus que l'angle de la buse. Au-dessus de 25° environ, les marches sont déjà plus étroites qu'une ligne : peu à gagner, et le dessous plat de la buse racle les lignes situées plus haut. | 20 ° | 1 – 60 |
| <a id="curved_speed"></a>**Vitesse sur les pentes**<br>`curved_speed` | Encore réduite là où Z dépasserait la vitesse de déplacement vertical. | 30 mm/s | 1 – 500 |
| <a id="nozzle_angle"></a>**Angle libre autour de la buse**<br>`nozzle_angle` | Angle entre le plateau et une règle qui touche la pointe de la buse et la première chose au-dessus : bloc de chauffe, chaussette en silicone, conduit d'air. Le plus petit, tout autour. 0 = pas mesuré, les surfaces courbes restent en escalier. | 0 ° | 0 – 80 |
| <a id="nozzle_reach"></a>**Hauteur libre autour de la buse**<br>`nozzle_reach` | Hauteur entre la pointe de la buse et la partie large la plus basse de la tête : conduit d'air, capteur de plateau, chariot. 0 = pas mesurée. | 0 mm | 0 – 200 |
| <a id="nozzle_flat"></a>**Dessous plat de la buse**<br>`nozzle_flat` | Diamètre de l'anneau plat autour du trou, à mesurer sur votre buse : il décide jusqu'où les passes courbes peuvent s'approcher d'un mur et de la pente possible. | 1 mm | 0.1 – 20 |
| <a id="z_acceleration"></a>**Accélération de Z**<br>`z_acceleration` | Limite de l'axe vertical dans le firmware : max_z_accel dans Klipper, M201 Z dans Marlin. Sert sur les surfaces courbes, où Z bouge avec la ligne. | 100 mm/s² | 1 – 50000 |
<!-- /settings -->

## Limites

- Beaucoup de têtes ont trop peu de place : il faut une buse fine qui dépasse.
- Le contrôle ne peut pas connaître une buse tordue, une pièce voilée ou une mauvaise mesure.
- Pas avec plusieurs filaments.

## Voir aussi

<!-- see: drawn_layers safety settings-levels -->
[Hauteur de couche dessinée à la main](drawn_layers.md) · [Sécurité](safety.md) · [Où s'applique un réglage](settings-levels.md)
