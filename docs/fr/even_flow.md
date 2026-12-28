<!-- words: égaliseur de pression lissage bowden -->
[Documentation](index.md) › Qualité d'impression

# Changements de débit progressifs

Entre une ligne rapide et une lente tracées sans arrêt, la rapide ralentit peu à peu : ni bourrelet ni creux à leur jonction. Pour les imprimantes sans pressure advance, surtout avec un long tube. Dans les réglages de vitesse.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Un plugin : éteint tant que vous ne l'allumez pas dans la page Plugins.*

## Comment faire

Onglet **Vitesse**, groupe **Débit** : donnez une valeur haute à **Changement de débit maximal**, puis baissez-la jusqu'à ce que la bosse après les angles disparaisse. Plus elle est basse, plus le ralentissement est long.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="flow_change"></a>**Changement de débit maximal**<br>`flow_change` | 0 = aucune limite. Plus la valeur est basse, plus le ralentissement est long : partez haut et baissez jusqu'à ce que le bourrelet après les angles disparaisse. Avec la pressure advance, laissez 0. | 0 mm³/s² | 0 – 10000 |
<!-- /settings -->

## Limites

- Avec l'avance de pression, laissez 0.

## Voir aussi

<!-- see: coast benches -->
[Arrêt anticipé en fin de ligne](coast.md) · [Bancs d'essai](benches.md)
