<!-- words: remplissage éclair creux léger économie -->
[Documentation](index.md) › Solidité, supports et adhérence

# Remplissage seulement sous les plafonds

Des branches partent des parois, seulement là où une face supérieure a besoin d'appui ; le reste est creux. Pour des pièces décoratives et des prototypes : cela n'apporte presque aucune solidité. Dans les réglages de remplissage.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Toujours présent.*

## Comment faire

Onglet **Solidité**, groupe **Remplissage** : allumez **Seulement sous les plafonds**. Des branches partent des parois là où une face du dessus a besoin d'appui ; le reste reste creux. La densité règle alors la distance entre les branches.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="tree_infill"></a>**Seulement sous les plafonds**<br>`tree_infill` | La densité règle alors l'écart entre les branches sous une face supérieure. La pièce est presque creuse : à éviter si elle porte une charge. Aussi pour un seul objet. | éteint |  |
| <a id="tree_infill_angle"></a>**Inclinaison des branches**<br>`tree_infill_angle` | De combien chaque couche peut dépasser de celle du dessous. Plus haut économise plus, plus bas est plus sûr. Aussi pour un seul objet. | 40 ° | 5 – 60 |
<!-- /settings -->

## Limites

- Cela n'ajoute presque aucune solidité : pour la décoration et les prototypes, pas pour une pièce qui porte une charge.

## Voir aussi

<!-- see: dense_skin thick_infill what_if -->
[Remplissage plus dense près des surfaces](dense_skin.md) · [Remplissage toutes les deux couches ou plus](thick_infill.md) · [Gagner du temps et de la matière](what_if.md)
