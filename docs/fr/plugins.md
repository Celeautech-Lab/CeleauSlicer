<!-- words: python développer api extension auteur licence -->
[Documentation](index.md) › Plugins et IA

# Écrire un plugin

Un fichier Python qui ajoute des réglages, du G-code, des avertissements, des boutons ou des pages.

> **Testé sur Windows.** Essayé à la main sur Windows 11. Les versions Linux et macOS n'ont été vérifiées que par des tests automatiques, jamais sur un vrai ordinateur.

Pas de compilateur, pas d'autre outil : on l'écrit, on l'installe dans la page **Plugins**, on redémarre. Interface 1, **expérimentale** : elle peut changer tant que de vrais plugins n'ont pas montré ce qui manque.

Le plus rapide : **Plugins → Écrire un plugin…** enregistre [un petit plugin qui marche](../../assets/plugins/starter.py). Modifiez-le.

## Le fichier

```python
from celeau_plugin import number

ID = "height_beep"        # minuscules, chiffres et _. À ne jamais changer : les réglages sont gardés sous ce nom
TITLE = "Beep at a height"
TIP = "The printer beeps when the print reaches a height you choose."
VERSION = "1.0"
AUTHOR = "Votre nom"
LICENSE = "MIT"           # à vous de choisir
API = 1
LINK = "https://…"        # facultatif : la page de votre plugin

SETTINGS = [number("height", "Beep at this height", 0, 0, 2000, "mm", "0 = never.")]

def before_layers(job):
    return [(job.settings["height"], "M300 S880 P200")] if job.settings["height"] else []
```

Les sept premiers noms sont obligatoires. Ils sont lus **sans exécuter le fichier** : mettez des valeurs simples, pas des calculs.

## Ce qu'il peut faire

Chaque fonction est facultative.

| Fonction | Quand | Rend |
| --- | --- | --- |
| `before_layers(job)` | pendant le tranchage | `[(hauteur, G-code)]`, ajouté avant la première couche au-dessus de cette hauteur |
| `gcode(text, job)` | à la fin du tranchage | tout le G-code du plateau, modifié |
| `check(plate, job)` | avant le tranchage | `[texte]` : des avertissements |
| `facts(plate, job, result)` | dans l'aperçu | `[texte]` : des lignes |
| `start(app)` | une fois, quand la fenêtre est prête | rien : ajoute des boutons et des pages |

- `job.settings` : vos réglages. `job.slicer` : ceux du slicer, en lecture seule (`layer_height`, `nozzle_diameter`, `bed_x`… le nom de chacun est dans son infobulle).
- `plate.parts` : `name`, `size`, `copies`, `settings`, `slicer`, et `triangles()` pour le maillage.
- `result` : `time_s`, `filament_mm`, `layers`, `height`.
- `app` : `add_tool`, `add_page`, `add_part`, `set`, `form`, `ask`, `message`, `load`, `save`, `plate`, `selected`, `window`, `tr`. Chacun est expliqué dans [celeau_plugin.py](../../src/celeau_plugin.py).

`gcode` et `before_layers` tournent à côté de la fenêtre, dans un autre fil : n'y touchez pas à la fenêtre.

Réglages : `number`, `whole`, `yes_no`, `text`, `choice`. Ils apparaissent dans l'onglet **Spécial**, sont enregistrés avec la série et les profils, et `per_object=True` permet une valeur par pièce.

Un deuxième exemple, qui fabrique une pièce à partir d'un formulaire : [wedge.py](../../assets/plugins/wedge.py).

## Français

```python
FRENCH = """
Beep at this height => Biper à cette hauteur
"""
```

Écrivez le plugin en anglais ; ces lignes sont montrées à un utilisateur français. Sans elles, l'anglais reste.

## Page d'aide

```python
HELP_FR = """
Allumez-le, puis donnez une hauteur.

## Limites

- Votre imprimante doit avoir un buzzer.
"""
```

Facultatif, en Markdown : c'est la page de votre plugin dans l'onglet **Aide**, avec ses réglages, et le **?** à côté de son nom l'ouvre. `HELP` pour la page en anglais.

## Plusieurs fichiers, autres bibliothèques

Mettez `plugin.py` et le reste dans un `.zip` ; à l'intérieur, utilisez `from .autre import chose`. Le logiciel contient la bibliothèque standard de Python, NumPy et PySide6. Tout le reste doit être dans l'archive.

## L'essayer

```
CeleauSlicer --plugin mon_plugin.py
```

charge le fichier pour cette fois, sans l'installer. Depuis les sources : `python src/main.py --plugin mon_plugin.py`. Une erreur s'affiche dans la page Plugins, avec sa ligne.

## Ce qui est refusé

Un plugin qui modifie le G-code est comparé à ce qu'on lui a donné. Le tranchage s'arrête, avec le nom du plugin dans le message, s'il :

- chauffe plus que le profil du plateau ;
- sort du plateau ou passe dessous ;
- ajoute un `G28`, qui pourrait faire descendre la buse sur une pièce ;
- perd `; BODYSTART` ou `; BODYEND`, là où la série est découpée.

Cela attrape des erreurs, pas tout : les macros d'une imprimante ne sont pas suivies. Le nom et la version du plugin sont écrits en haut du G-code.

## Ce que risque un utilisateur

Python ne sait pas enfermer un plugin : il a les droits de la personne qui le lance. Le logiciel le dit, montre ce que le code semble utiliser (réseau, fichiers, autres programmes), n'exécute rien avant l'accord, et ne charge pas un fichier qui a changé depuis. Facilitez la confiance : publiez la source, et n'utilisez que le nécessaire.

`import slicer` ou `import ui` fonctionne, mais c'est l'intérieur du logiciel : la version suivante peut le casser, et l'utilisateur en est prévenu. S'il manque quelque chose dans `celeau_plugin`, demandez-le.

## Licence

**Votre plugin est à vous, sous la licence que vous choisissez :** voir [LICENSE-PLUGINS.md](../../LICENSE-PLUGINS.md) (en anglais). Pour en vendre un, demandez d'abord : c'est un usage commercial de CeleauSlicer. `celeau_plugin.py` et les exemples sont sous licence MIT : copiez-les librement. Le reste de CeleauSlicer ne l'est pas : ne le copiez pas dans un plugin sous une autre licence.

**GPL ou AGPL.** La Free Software Foundation considère qu'un plugin qui partage ses données avec le programme qui le charge forme avec lui [un seul programme combiné](https://www.gnu.org/licenses/gpl-faq.html#GPLPlugins). La licence de CeleauSlicer n'est pas compatible. Si tout le code est de vous, vous pouvez ajouter une exception qui l'autorise ; si vous avez repris du code d'OrcaSlicer, de PrusaSlicer ou de Cura, vous ne pouvez pas. Ceci n'est pas un avis juridique.
