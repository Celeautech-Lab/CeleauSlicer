<!-- words: installation mac macos apple dmg nouvelle version mise à jour désinstaller éditeur inconnu -->
[Documentation](index.md) › Démarrer

# Installer, mettre à jour, supprimer

Windows, macOS et Linux. Ni compte, ni droits d'administrateur.

> **Testé sur Windows.** Essayé à la main sur Windows 11. Les versions Linux et macOS n'ont été vérifiées que par des tests automatiques, jamais sur un vrai ordinateur.

## Windows

1. Téléchargez `CeleauSlicer-Windows-x64-setup.exe` depuis la page [Releases](https://github.com/Celeautech-Lab/CeleauSlicer/releases) et lancez-le.
2. Windows prévient d'un éditeur inconnu : l'installateur n'est pas encore signé. **Informations complémentaires**, puis **Exécuter quand même**. GitHub affiche le SHA-256 de chaque fichier : comparez-le au vôtre en cas de doute (`Get-FileHash FICHIER` dans PowerShell).
3. L'application est dans le menu Démarrer, et les fichiers `.celeau` s'ouvrent par un double-clic.

## macOS

macOS 15 ou plus récent, sur un Mac à puce Apple (M1 ou plus récente). **Jamais essayé sur un vrai Mac**, seulement par des tests automatiques sur les machines de GitHub (macOS 15 et 26). La vue 3D n'a été vue que sur macOS 15 : leurs Mac sous macOS 26 n'ont pas de carte graphique.

1. Téléchargez `CeleauSlicer-macOS-AppleSilicon.dmg`, ouvrez-le, et glissez CeleauSlicer dans **Applications**.
2. Ouvrez-le. macOS refuse la première fois : Apple n'a pas contrôlé cette application, ce qui demande un compte de développeur payant. Fermez le message, puis **Réglages Système** → **Confidentialité et sécurité** → **Ouvrir quand même**, tout en bas.
3. À la première connexion à une imprimante, macOS demande si CeleauSlicer peut chercher des appareils sur votre réseau local : autorisez-le.

Les raccourcis écrits `Ctrl` dans cette documentation utilisent `Cmd`.

## Linux

**Jamais essayé sur un vrai ordinateur**, seulement par des tests automatiques sur Ubuntu 24.04.

Décompressez `CeleauSlicer-Linux-x64.tar.gz` et lancez `CeleauSlicer`. La vue 3D demande OpenGL 3.3.

## Mettre à jour

À sa deuxième ouverture, CeleauSlicer demande s'il peut surveiller les nouvelles versions. Si vous dites oui, il demande à GitHub, une fois par jour au plus, le numéro de la dernière, et affiche une ligne en haut de la fenêtre quand il y en a une plus récente. Il n'installe rien tout seul. Rien n'est envoyé sur vous ni sur vos pièces ; GitHub voit l'adresse Internet de votre ordinateur, comme n'importe quel site. Pour changer d'avis, ou regarder tout de suite : **Réglages** → **À propos**.

Lancez ensuite le nouvel installateur par-dessus l'ancien, CeleauSlicer fermé ; sur un Mac, glissez le nouveau dans Applications et remplacez. Réglages et profils restent.

Si Windows dit que le programme tourne alors que sa fenêtre est fermée, une application d'IA le garde ouvert : voir [Imprimer en discutant avec une IA](assistant.md).

## Supprimer

Paramètres de Windows → Applications → CeleauSlicer ; sur un Mac, glissez-le d'Applications vers la Corbeille. Vos réglages et profils restent dans votre dossier de configuration : **Réglages** → **Stockage** montre où, pour le supprimer à la main.

## Langue

Anglais au premier démarrage. Le français, ou la langue du système : **Réglages** → **Apparence**.
