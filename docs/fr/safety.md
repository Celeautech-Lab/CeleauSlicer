<!-- words: danger incendie arrêt d'urgence sans surveillance collision garantie -->
[Documentation](index.md) › Bon à savoir

# Sécurité

Ce que ce logiciel vérifie, ce qu'il ne peut pas savoir, et comment essayer du nouveau sans casser une machine.

## Ce qui est vérifié

- les pièces sont dans le plateau, ne se chevauchent pas, et restent sous les hauteurs limites ;
- la buse n'entre jamais dans ce qui est déjà imprimé, sur le trajet fini des pièces ;
- les températures et les vitesses restent dans les limites des profils ;
- le G-code est relu : volume, modes, rétractions.

## Ce que personne ne vérifie pour vous

- **Votre G-code de début, de fin et de transition**, les macros de votre imprimante, vos scripts.
- **Le plateau :** une pièce oubliée peut casser la machine. Une caméra aide, elle ne remplace pas un coup d'œil.
- **La résistance d'une pièce.** N'y confiez jamais la sécurité de quelqu'un : escalade, véhicules, levage, pression, courant du secteur, usage médical, jouets de petits enfants.
- **Les aliments :** les couches imprimées retiennent les bactéries, et filaments et buses sont rarement certifiés.

## Essayer du nouveau, dans cet ordre

1. Lire le G-code, et l'aperçu.
2. Sans pièce, à froid, buse haute.
3. Avec une petite pièce, une main sur l'interrupteur.
4. Ensuite seulement, plus long.

## Imprimer sans personne à côté

Une série, une file, une éjection ou une IA peuvent lancer une impression alors que personne n'est là. Une imprimante 3D chauffe à plus de 200 °C : gardez un détecteur de fumée à côté, rien qui brûle autour, et ne laissez pas une machine seule avant de lui faire confiance.

## Aucune garantie

Le logiciel est donné tel quel, sous sa [licence](../../LICENSE). Vous êtes responsable de ce que fait votre machine.
