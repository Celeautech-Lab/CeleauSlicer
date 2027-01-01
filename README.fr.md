<img src="assets/icon/app_icon.svg" width="96" alt="">

# CeleauSlicer

[English](README.md)

Un slicer pour imprimantes 3D FDM, pensé pour **l'impression en série** : on prépare des plateaux, on les tranche, et on les enchaîne en un seul G-code qui retire chaque pièce avant la suivante. C'est aussi un slicer complet pour une seule pièce.

Ni cloud, ni compte. Les seules connexions sont celles que vous ouvrez vers vos imprimantes, sur votre réseau local ; et, si vous dites oui, un coup d'œil par jour au numéro de la dernière version. Windows, macOS et Linux. Le logiciel démarre en anglais : le français se choisit dans Settings → Appearance → Language.

> **État : 1.4.0. Aucune pièce n'a encore été imprimée avec.** Le G-code est vérifié par le calcul (volume, géométrie, vitesses, chocs avec ce qui est déjà imprimé), pas sur une machine. Commencez par une pièce simple, à côté de l'arrêt d'urgence. [Racontez-nous comment ça s'est passé](https://github.com/Celeautech-Lab/CeleauSlicer/issues/new/choose) : c'est ce dont le projet a le plus besoin.

![La page Préparer](media/prepare.png)

## Ce qu'il fait

- **Trancher** STL, 3MF, OBJ et STEP, avec ce qu'on attend d'un slicer : supports, parois à largeur variable, 16 motifs de remplissage, pinceaux de couture et de supports, volumes modificateurs, plusieurs filaments, arcs, aperçu couche par couche. [Liste complète](docs/fr/features.md)
- **Imprimer en série :** ordre, quantités, cycles, éjection entre les pièces, un numéro sur chaque pièce, coût par pièce, relance des seules pièces ratées. [Séries](docs/fr/series.md)
- **Mode simple :** vous dites à quoi sert chaque pièce (décoration, prototype, pièce solide, pièce qui s'emboîte…), les réglages suivent, chacun avec sa raison. Tous les réglages restent à un clic.
- **Parler à votre imprimante** sur le réseau local : Klipper, Bambu Lab, Prusa, Creality, Elegoo, FlashForge, Duet, OctoPrint. [Imprimantes](docs/fr/connect.md)
- **Plugins :** ce qui ne sert qu'à certains est éteint tant qu'ils ne l'allument pas. 36 sont fournis (mode ingénieur, surfaces non planaires, file d'impression, bobines, balances…), et vous pouvez [écrire le vôtre](docs/fr/plugins.md) en Python.
- **Préparer une impression en discutant** avec Claude, ChatGPT, Gemini ou une autre IA, si vous l'autorisez. [Imprimer en discutant avec une IA](docs/fr/assistant.md)

## Installer

Les fichiers sont sur la page [Releases](https://github.com/Celeautech-Lab/CeleauSlicer/releases), où GitHub affiche le SHA-256 de chacun.

- **Windows :** lancez `CeleauSlicer-Windows-x64-setup.exe`. Il s'installe pour vous seul, sans droits d'administrateur. Pour mettre à jour, lancez le nouveau : réglages et profils restent. Il n'est pas encore signé : Windows prévient d'un éditeur inconnu.
- **macOS** 15 ou plus récent, puce Apple : ouvrez `CeleauSlicer-macOS-AppleSilicon.dmg` et glissez CeleauSlicer dans Applications. Apple ne l'a pas contrôlé, macOS refuse donc la première ouverture : [comment l'autoriser](docs/fr/install.md#macos).
- **Linux :** décompressez `CeleauSlicer-Linux-x64.tar.gz` et lancez `CeleauSlicer`.

> **Les versions macOS et Linux n'ont jamais été essayées sur un vrai ordinateur**, seulement par des tests automatiques sur les machines de GitHub. La version Windows a été utilisée à la main. Si vous essayez l'une des deux autres, [dites-nous comment ça se passe](https://github.com/Celeautech-Lab/CeleauSlicer/issues/new/choose).

## Première impression

1. **Décrivez votre imprimante.** Aucune machine n'est préréglée. Le mieux : ouvrez un G-code ou un projet fait pour elle par le slicer que vous utilisez déjà (Bambu Studio, OrcaSlicer, Creality Print, PrusaSlicer). Les dimensions et les G-codes de début et de fin sont lus dans votre fichier. Sinon, tapez les valeurs.
2. **Ajoutez une petite pièce** que vous connaissez bien, choisissez le filament, appuyez sur **Trancher**.
3. **Regardez l'aperçu** couche par couche, et le G-code au début du fichier.
4. **Exportez le plateau**, imprimez, et restez près de la machine pendant les premières couches.

Les profils sont des points de départ, pas des réglages au point : **Régler mon imprimante…** déroule les pièces d'essai dans le bon ordre.

## Documentation

**[Sommaire](docs/fr/index.md)** : des guides, une page par fonction, tous les réglages, et [ce qui a vraiment été testé](docs/fr/status.md). Elle est aussi dans le logiciel, sans connexion : onglet **Aide**, petit **?** à côté des titres, `Ctrl` + clic ou `F1` ailleurs.

## Participer

Vous l'avez essayé sur une vraie imprimante, ou trouvé un bug ? [Ouvrez un ticket](https://github.com/Celeautech-Lab/CeleauSlicer/issues/new/choose), en français ou en anglais. Un problème de sécurité s'envoie à [l'adresse de SECURITY.md](SECURITY.md), pas dans un ticket. Pour du code, lisez d'abord [CONTRIBUTING.md](CONTRIBUTING.md) : un plugin ne demande aucune autorisation, une modification ici demande un accord.

## Licence

Code **consultable**, sous [PolyForm Noncommercial License 1.0.0](LICENSE) : gratuit pour un usage personnel et non commercial. Un usage commercial demande un accord écrit : Antoine Navarro EI (CeleauTech), [celeautech.contact@gmail.com](mailto:celeautech.contact@gmail.com). Un plugin appartient à son auteur, sous la licence qu'il choisit : [LICENSE-PLUGINS.md](LICENSE-PLUGINS.md).

Le moteur de tranchage a été écrit à partir de la géométrie et d'algorithmes publiés. Il ne contient aucun code de Slic3r, PrusaSlicer, Bambu Studio, OrcaSlicer ou Cura. Composants utilisés et licences : [README en anglais](README.md#license).
