<!-- words: compensation trous tolérance ajustement diamètre trop petit -->
[Documentation](index.md) › Qualité d'impression

# Trous à la cote

Agrandit les trous seuls, sans toucher l'extérieur de la pièce, et seulement jusqu'au diamètre choisi. Imprimez une plaque percée, mesurez, entrez ce qui manque. Dans les réglages de précision.

> **Pas testé avec des pièces imprimées.** Le calcul est vérifié par des tests automatiques. Aucune pièce imprimée n'a été mesurée.

*Toujours présent.*

## Comment faire

1. Imprimez une plaque avec des trous de plusieurs diamètres, et mesurez-les.
2. Onglet **Qualité**, groupe **Précision** : tapez ce qui manque sur le diamètre dans **Agrandir les trous de**.
3. Si seuls les petits sont faux, donnez le plus grand diamètre à corriger.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="hole_compensation"></a>**Agrandir les trous de**<br>`hole_compensation` | Sur le diamètre. Trous verticaux seulement : ce qui manque entre le modèle et le pied à coulisse. Aussi pour un seul objet. | 0 mm | -1 – 1 |
| <a id="hole_max"></a>**Trous jusqu'à**<br>`hole_max` | Diamètre du plus grand trou agrandi. 0 = tous. Aussi pour un seul objet. | 0 mm | 0 – 1000 |
<!-- /settings -->

## Limites

- Trous verticaux seulement. L'extérieur de la pièce n'est pas touché.

## Voir aussi

<!-- see: small_walls shrinkage measure -->
[Petits contours plus lents](small_walls.md) · [Retrait de la matière](shrinkage.md) · [Mesurer](measure.md)
