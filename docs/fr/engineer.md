<!-- words: labo éprouvettes traction flexion résistance fiche matière module -->
[Documentation](index.md) › Mode ingénieur

# Mode ingénieur

La page Labo : éprouvettes pour une matière et résistance mesurée, plans d'expérience, historique de ce qui a été imprimé et essais faits sur de vraies pièces. Donne les réglages pour la résistance demandée.

> **Pas testé avec de vraies éprouvettes.** Les statistiques ont été comparées à statsmodels et SciPy. Aucune éprouvette n'a été imprimée ni cassée.

*Un plugin : éteint tant que vous ne l'allumez pas dans la page Plugins.*

Un plugin : allumez-le dans la page **Plugins**, et redémarrez. Il ajoute la page **Labo**.

## Essayer une matière

1. **Éprouvettes d'un matériau** : traction et flexion dans trois directions, et une série qui fait varier les parois et le remplissage, tranchées avec vos propres profils.
2. Imprimez-les, mesurez la largeur et l'épaisseur de chaque éprouvette, cassez-les.
3. Tapez les forces, ou lisez l'export texte de la machine d'essai.

La **fiche matière** donne alors la moyenne, la dispersion, le rapport entre les couches et dans les couches, le module (en flexion, ou en traction avec un extensomètre), et une **valeur de calcul** : 90 % des éprouvettes sont plus résistantes, avec 95 % de confiance.

## Demander une résistance

La fiche propose les parois et le remplissage pour la résistance que vous voulez. Les essais sur de vraies pièces l'affinent.

## Historique

Les réglages derrière chaque numéro de pièce, et les essais faits sur de vraies pièces.

## Limites

- Une fiche ne vaut que pour la machine, le filament et les réglages qui ont imprimé les éprouvettes, sous une charge statique courte.
- Ce n'est pas une certification, et rien ne prédit encore la résistance d'une pièce.
- Une éprouvette de traction posée sur la tranche a besoin de supports : poncez leurs marques avant l'essai.

## Voir aussi

[Plans d'expériences](experiments.md)
