<!-- words: objet par objet séquentiel collision portique -->
[Documentation](index.md) › Production en série

# Objets l'un après l'autre

Termine chaque objet du plateau avant le suivant : un raté ne perd que l'objet en cours, et pas de fils entre les pièces. Le dégagement de votre tête d'impression doit d'abord être mesuré. Dans les modes spéciaux.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Toujours présent.*

## Comment faire

1. Mesurez votre tête d'impression, et tapez les valeurs dans les réglages de l'imprimante : **Dégagement autour de la buse** et **Dégagement sous le portique**.
2. Allumez **Imprimer les objets l'un après l'autre**, onglet **Spécial**.
3. **Plus** → **Ranger pour imprimer un par un** espace les objets comme ces mesures le demandent.

**Premières couches de tous les objets d'abord** permet de surveiller toutes les premières couches au début.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="one_by_one"></a>**Imprimer les objets l'un après l'autre**<br>`one_by_one` | Les plus bas d'abord. Pas avec plusieurs filaments. | éteint |  |
| <a id="first_layers_first"></a>**Premières couches de tous les objets d'abord**<br>`first_layers_first` | Vous surveillez toutes les premières couches au début, puis chaque objet est terminé à son tour. | éteint |  |
| <a id="head_radius"></a>**Dégagement autour de la buse**<br>`head_radius` | Plus grande distance entre la buse et le bord de la tête, ventilateurs compris : à mesurer sur votre machine. Sert à imprimer les objets l'un après l'autre. | 0 mm | 0 – 1000 |
| <a id="head_height"></a>**Dégagement sous le portique**<br>`head_height` | Hauteur entre la pointe de la buse et le point le plus bas de l'axe qui porte la tête : à mesurer sur votre machine. | 0 mm | 0 – 5000 |
<!-- /settings -->

## Limites

- Les objets les plus bas sont imprimés d'abord. Pas avec plusieurs filaments.
- Une mauvaise mesure peut envoyer la tête dans une pièce finie : faites la première impression à côté de l'arrêt d'urgence.

## Voir aussi

<!-- see: resume_print skip_object safety -->
[Reprendre une impression ratée](resume_print.md) · [Abandonner un objet en cours d'impression](skip_object.md) · [Sécurité](safety.md)
