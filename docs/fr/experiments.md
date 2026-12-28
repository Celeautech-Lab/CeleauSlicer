<!-- words: plan d'expérience factoriel taguchi analyse de variance -->
[Documentation](index.md) › Mode ingénieur

# Plans d'expériences

Changer plusieurs réglages à la fois, et en apprendre plus avec moins d'impressions.

> **Pas testé avec de vraies éprouvettes.** Les statistiques ont été comparées à statsmodels et SciPy. Aucune éprouvette n'a été imprimée ni cassée.

![Plans d'expériences, avec des résultats simulés](../../media/experiments.png)

*Résultats simulés : aucune pièce n'a été imprimée pour cette image.*

1. Dans la page **Labo**, faites un **Nouveau plan** : les réglages à faire varier, leurs valeurs, et ce que vous mesurerez.
2. Choisissez le type de plan : complet, fraction X^(n-k) avec 2 à 5 valeurs par réglage (résolution, générateurs modifiables, relation de définition, tables de Taguchi usuelles), Plackett-Burman, Box-Behnken, composite centré, ou les essais les plus informatifs pour un nombre que vous choisissez.
3. Les essais sortent dans un ordre aléatoire, en pièces numérotées, sur des plateaux qui regroupent ce qui change toute la machine.
4. Tapez les résultats, collez-les, ou lisez un CSV.
5. Lisez les effets, l'analyse de variance, les courbes, les cartes et les contrôles du modèle. **Meilleurs réglages** donne les valeurs pour un ou plusieurs résultats, avec un intervalle, et trois pièces pour les confirmer.

## Limites

- Un réglage qui change tout le plateau, comme la température, est mélangé avec tout ce qui diffère entre deux impressions. La page le dit.
- En dehors de la plage essayée, le modèle ne sait rien.
