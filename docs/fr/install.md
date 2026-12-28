<!-- words: installation mise à jour désinstaller éditeur inconnu -->
[Documentation](index.md) › Démarrer

# Installer, mettre à jour, supprimer

Windows et Linux. Ni compte, ni droits d'administrateur, rien n'est envoyé.

> **Testé sur Windows.** Essayé à la main sur Windows 11, et par des tests automatiques sur Windows et Linux.

## Windows

1. Téléchargez `CeleauSlicer-Windows-x64-setup.exe` depuis la page [Releases](https://github.com/Celeautech-Lab/CeleauSlicer/releases) et lancez-le.
2. Windows prévient d'un éditeur inconnu : l'installateur n'est pas encore signé. **Informations complémentaires**, puis **Exécuter quand même**. GitHub affiche le SHA-256 de chaque fichier : comparez-le au vôtre en cas de doute (`Get-FileHash FICHIER` dans PowerShell).
3. L'application est dans le menu Démarrer, et les fichiers `.celeau` s'ouvrent par un double-clic.

Le `.zip` est la même application sans installation : décompressez-le où vous voulez.

## Linux

Décompressez `CeleauSlicer-Linux-x64.tar.gz` et lancez `CeleauSlicer`. La vue 3D demande OpenGL 3.3.

## Mettre à jour

Lancez le nouvel installateur par-dessus l'ancien, CeleauSlicer fermé. Réglages et profils restent.

Si Windows dit que le programme tourne alors que sa fenêtre est fermée, une application d'IA le garde ouvert : voir [Imprimer en discutant avec une IA](assistant.md).

## Supprimer

Paramètres de Windows → Applications → CeleauSlicer. Vos réglages et profils restent dans votre dossier de configuration : **Réglages** → **Stockage** montre où, pour le supprimer à la main.

## Langue

Anglais au premier démarrage. Le français, ou la langue du système : **Réglages** → **Apparence**.
