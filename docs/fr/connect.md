<!-- words: réseau adresse ip code accès mode développeur caméra -->
[Documentation](index.md) › Imprimantes

# Connecter une imprimante

Envoyer, lancer et suivre une impression depuis l'application, sur le réseau local.

> **Pas testé sur une vraie imprimante.** Essayé seulement avec des imprimantes simulées.

![La page Imprimante, avec des imprimantes simulées](../../media/printer.png)

1. Sur la page **Imprimante**, appuyez sur **Ajouter une imprimante**. **Reconnaître** trouve le type d'imprimante d'après son adresse.
2. Appuyez sur **Connecter**. Rien n'est envoyé avant.
3. Choisissez un fichier, ou générez la série, puis envoyez-la, ou envoyez et imprimez. Plusieurs imprimantes peuvent lancer la même série après une seule confirmation.

| Imprimantes | Connexion | Sur l'imprimante |
| --- | --- | --- |
| Klipper: Voron, QIDI, Sovol, Elegoo Neptune 4, Snapmaker U1, Creality rootée… | Moonraker | clé API si vous en avez mis une |
| **Bambu Lab** (X1, P1, A1, P2, H2…) | MQTT et FTPS | LAN Only **et** mode développeur, code d'accès |
| **Bambu Lab, sans mode développeur** | `.gcode.3mf` ouvert dans Bambu Connect ou Bambu Studio, ou copié sur une carte | rien |
| Prusa MK4, MK3.9, MINI, XL, CORE One | PrusaLink | nom d'utilisateur et mot de passe |
| Creality K1, K2, Hi, Ender-3 V3 / KE, firmware d'origine | WebSocket du fabricant | rien |
| Elegoo Centauri Carbon, Centauri Carbon 2 | SDCP, ou MQTT de l'imprimante | code d'accès (2) |
| FlashForge Adventurer 5M, 5M Pro, AD5X | HTTP du fabricant | numéro de série et code de contrôle ; origine au milieu du plateau |
| Duet (RepRapFirmware 3+) | HTTP | mot de passe si vous en avez mis un |
| N'importe quelle imprimante USB | OctoPrint | clé API |

## Bon à savoir

- **Bambu Lab.** Depuis 2025, leur firmware refuse les ordres d'un autre logiciel sauf si le mode développeur est allumé, et ce mode retire l'imprimante du cloud. Cette application ne cherche pas à le contourner. Les bobines de l'AMS sont lues, associées par matière et couleur, et montrées avant le lancement. Un fichier fait pour un modèle est refusé par un autre : leurs séquences de début ne sont pas compatibles. La première connexion enregistre le certificat de l'imprimante ; un autre, plus tard, est refusé.
- **Numéro de la pièce.** Klipper, OctoPrint et Duet disent où ils en sont dans le fichier : le numéro est exact. Les autres ne donnent que le temps : il est marqué ≈.
- **Caméra :** montrée quand l'imprimante en déclare une, seulement tant que la page est ouverte.

## Limites

- Pas disponibles : Anycubic (son mode local demande un certificat tiré de son propre slicer), les imprimantes qui n'ont qu'une connexion cloud, l'USB sans OctoPrint, les caméras H.264 (X1, P2, H2).
- La plupart de ces connexions ne sont pas chiffrées : quelqu'un sur le même réseau peut les lire. Les adresses publiques d'Internet sont refusées.
- Les adresses, clés et codes restent sur cet ordinateur, en clair, jamais dans un fichier `.celeau`.

Les protocoles de Bambu Lab, Creality et Elegoo ne sont pas tous publiés par leurs fabricants. Sources : [The Printer Protocol Orchard](https://github.com/ChestnutLabs/printer-protocol-orchard) de Chestnut Labs (MIT / CC BY 4.0), [OpenBambuAPI](https://github.com/Doridian/OpenBambuAPI), [Bambu Lab et les logiciels tiers (en anglais)](https://wiki.bambulab.com/en/software/third-party-integration), [FlashForge API documentation](https://github.com/parallel-7/flashforge-api-docs), [PrusaLink](https://github.com/prusa3d/Prusa-Link-Web), [OctoPrint](https://docs.octoprint.org/en/master/api/).
