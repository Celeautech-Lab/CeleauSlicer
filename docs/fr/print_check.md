<!-- words: île dans le vide surplomb avertissement haute -->
[Documentation](index.md) › Qualité d'impression

# Contrôle avant impression

Après le tranchage, liste ce qui rate souvent avec sa hauteur : un îlot qui commence dans le vide, un grand surplomb sans support, une pièce haute sur une petite base. Un clic montre la couche.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Toujours présent.*

## Comment faire

Après le tranchage, l'aperçu liste ce qui rate souvent, avec sa hauteur. Cliquez sur une ligne pour voir la couche.

Il cherche les îles qui commencent dans le vide, les grands surplombs sans support, et les pièces hautes sur une petite base.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="print_check"></a>**Chercher ce qui peut rater**<br>`print_check` | Montré dans l'aperçu. Ne change rien au G-code. | allumé |  |
<!-- /settings -->

## Limites

- Une liste vide ne promet pas une impression réussie : seules ces trois causes sont connues.
- Rien n'est changé dans le G-code.

## Voir aussi

<!-- see: preview bare_bridges raft -->
[Aperçu](preview.md) · [Pas de support sous les ponts](bare_bridges.md) · [Raft](raft.md)
