<!-- words: coupure de courant panne reprendre hauteur -->
[Documentation](index.md) › Production en série

# Reprendre une impression ratée

À partir de la hauteur déjà imprimée, mesurée au pied à coulisse : fait un G-code qui continue sur place, ou un plateau avec seulement le haut manquant, à coller. Menu Plus.

> **Jamais imprimé.** Le G-code est vérifié par le calcul (tests automatiques), pas sur une machine.

*Toujours présent.*

## Comment faire

1. Mesurez au pied à coulisse la hauteur vraiment imprimée.
2. Ouvrez **Plus** → **Reprendre une impression ratée…** et tapez-la.
3. Choisissez **le haut manquant seul**, à imprimer à part puis à coller (proposé en premier), ou **continuer sur place**.

## Limites

- Continuer sur place fait passer la buse au-dessus d'une pièce déjà là. Lisez le G-code, et restez à côté de la machine.
- Sur place : seulement si les moteurs n'ont jamais été relâchés ni l'imprimante redémarrée depuis, et si la pièce tient encore bien.
- La jonction entre les deux moitiés est un point faible.

## Voir aussi

<!-- see: one_by_one skip_object safety -->
[Objets l'un après l'autre](one_by_one.md) · [Abandonner un objet en cours d'impression](skip_object.md) · [Sécurité](safety.md)
