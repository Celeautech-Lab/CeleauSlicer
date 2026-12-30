<!-- words: plugin installer allumer éteindre confiance supprimer -->
[Documentation](index.md) › Plugins et IA

# Utiliser les plugins

Ce qui ne sert qu'à certaines imprimantes, certains métiers ou certains goûts est éteint tant que vous ne l'allumez pas.

> **Testé sur Windows.** Essayé à la main sur Windows 11. Les versions Linux et macOS n'ont été vérifiées que par des tests automatiques, jamais sur un vrai ordinateur.

![La page Plugins](../../media/plugins.png)

- **Utiles pour vous** propose ceux qui conviennent à votre imprimante et à la série ouverte.
- Allumez un interrupteur, puis **Redémarrer maintenant** : la série ouverte revient telle quelle.
- Le **?** à côté de chacun ouvre sa page.

34 sont fournis avec l'application. La recherche des réglages dit quand ce que vous cherchez est dans un plugin éteint.

## Plugins d'autres personnes

**Installer un plugin…** lit le fichier sans l'exécuter, puis montre qui l'a fait, sous quelle licence, ce qu'il fait et ce que son code semble utiliser. Un plugin a **vos droits sur votre ordinateur**, et personne ne le vérifie ici : n'en installez un que si vous savez d'où il vient.

## Quand quelque chose ne va pas

- Un plugin qui échoue est nommé, sur cette page.
- Après un démarrage qui n'a pas abouti, le suivant les laisse tous de côté. Vous pouvez le demander : `CeleauSlicer --no-plugins`.
- Un fichier modifié depuis son installation n'est pas chargé.

## Limites

- Un plugin éteint garde ses réglages et ses avertissements dans une série qui s'en sert : couper un bouton ne change jamais une pièce en silence.
- Ce qu'un plugin ajoute au G-code est refusé s'il chauffe plus que le profil, sort du plateau ou prend l'origine. C'est contre les erreurs, pas contre la malveillance.

## Voir aussi

[Écrire un plugin](plugins.md)
