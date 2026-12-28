<!-- words: pause écrou aimant roulement insérer -->
[Documentation](index.md) › Créer et modifier des pièces

# Pause pour insert

Trouve les logements que l'impression va refermer et met en pause juste avant : posez un écrou, un aimant ou un roulement, puis reprenez. Met aussi en pause à n'importe quelle hauteur. Menu Plus.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Un plugin : éteint tant que vous ne l'allumez pas dans la page Plugins.*

## Comment faire

1. Ouvrez **Plus** → **Pause pour insert…** : les logements que l'impression va refermer sont listés.
2. Cochez ceux où vous mettez quelque chose : l'imprimante se met en pause juste avant le toit.
3. Pour une pause ailleurs, tapez les hauteurs dans **Pause à ces hauteurs**, onglet **Spécial**, ou utilisez le bouton de l'aperçu.

## Réglages

<!-- settings -->
| Réglage | Ce qu'il fait | Au départ | Limites ou choix |
| --- | --- | --- | --- |
| <a id="pause_heights"></a>**Pause à ces hauteurs**<br>`pause_heights` | En mm, séparées par des espaces, par exemple 12.4 20. L'imprimante s'arrête avant la première couche au-dessus. Dans une série, chaque pièce s'y arrête. | — |  |
<!-- /settings -->

## Limites

- Ce que vous mettez doit rester sous le bord du logement : la buse passe juste au-dessus.
- Un aimant doit être collé, sinon il saute sur la buse.
- Dans une série, chaque pièce s'arrête là.

## Voir aussi

<!-- see: preview filaments -->
[Aperçu](preview.md) · [Plusieurs filaments dans une pièce](filaments.md)
