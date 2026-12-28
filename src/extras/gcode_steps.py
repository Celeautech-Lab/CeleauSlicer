"""What happens to the G-code after the slicing: lines replaced, then programs of the user."""

from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
import sys

TITLE = "Replacements and scripts after the slicing"
TIP = "Replaces texts in the G-code, written in the settings of the printer; then runs your own programs on each file saved or sent. The programs stay on this computer: never written in a profile nor in a series."
ASKED = "G-code substitutions and post-processing scripts: standard in PrusaSlicer and OrcaSlicer"
ORDER = 59                               # before the binary G-code
GROUP = "comfort"
PLUGIN = True
NAME, LIMIT = "gcode_steps", 600

SETTINGS = (("printer", "Printer", "G-code", [
    ("gcode_replace", "Replacements", "", {"multiline": True, "advanced": True,
     "tip": "One on each line: what to find --> what to write. Between slashes, it is a regular expression: /^M106 S(\\d+)$/ --> M106 P1 S\\1. Applied to the whole file of each plate."}),
]),)

FRENCH = r"""
Replacements and scripts after the slicing => Remplacements et scripts après le tranchage
Replaces texts in the G-code, written in the settings of the printer; then runs your own programs on each file saved or sent. The programs stay on this computer: never written in a profile nor in a series. => Remplace des textes dans le G-code, écrits dans les réglages de l'imprimante ; puis lance vos propres programmes sur chaque fichier enregistré ou envoyé. Les programmes restent sur cet ordinateur : jamais écrits dans un profil ni dans une série.
Replacements => Remplacements
One on each line: what to find --> what to write. Between slashes, it is a regular expression: /^M106 S(\d+)$/ --> M106 P1 S\1. Applied to the whole file of each plate. => Un par ligne : ce qu'il faut trouver --> ce qu'il faut écrire. Entre barres obliques, c'est une expression régulière : /^M106 S(\d+)$/ --> M106 P1 S\1. Appliqué à tout le fichier de chaque plateau.
Scripts after the slicing => Scripts après le tranchage
Your own programs, run on each G-code file saved or sent, one on each line. The path of the file is added at the end. Only write here programs that you trust. => Vos propres programmes, lancés sur chaque fichier de G-code enregistré ou envoyé, un par ligne. Le chemin du fichier est ajouté à la fin. N'écrivez ici que des programmes de confiance.
Run them => Les lancer
A file is not sent when one of them fails. => Un fichier n'est pas envoyé quand l'un d'eux échoue.
Replacement {0}: no “-->” => Remplacement {0} : pas de « --> »
Replacement {0}: {1} => Remplacement {0} : {1}
the replacements removed the marks of the start or of the end of the part => les remplacements ont supprimé les repères de début ou de fin de la pièce
The script {0} cannot be run: {1} => Le script {0} ne peut pas être lancé : {1}
The script {0} failed: {1} => Le script {0} a échoué : {1}
The script {0} left no file => Le script {0} n'a laissé aucun fichier
"""


def rules(text: str) -> list[tuple[re.Pattern, object]]:
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        if "-->" not in line:
            raise ValueError(f"Replacement {n}: no “-->”")
        find, put = line.split("-->", 1)
        find, put = find.strip(), put.strip().replace("\\n", "\n")
        try:
            if len(find) > 2 and find[0] == find[-1] == "/":
                rule = re.compile(find[1:-1], re.M)
                rule.sub(put, "")
                out.append((rule, put))
            elif find:
                out.append((re.compile(re.escape(find)), lambda _m, put=put: put))
        except (re.error, IndexError) as exc:
            raise ValueError(f"Replacement {n}: {exc}") from None
    return out


def rewrite(config: dict, text: str) -> str:
    """Whole G-code of a plate, its marks kept."""
    if not config.get("gcode_replace", "").strip():
        return text
    from validator import BODYEND_TAG, BODYSTART_TAG
    for rule, put in rules(config["gcode_replace"]):
        text = rule.sub(put, text)
    if any(text.count(f"\n{t}\n") != 1 for t in (BODYSTART_TAG, BODYEND_TAG)):
        raise ValueError("the replacements removed the marks of the start or of the end of the part")
    return text


def commands() -> list[str]:
    import extras
    data = extras.load(NAME)
    return [c.strip() for c in data.get("scripts", []) if isinstance(c, str) and c.strip()] if data.get("on", True) else []


def written(path) -> None:
    for command in commands():
        words = shlex.split(command, posix=sys.platform != "win32")
        words = [w.strip('"') for w in words]
        if words[0].lower().endswith(".py"):
            words = [shutil.which("py") or shutil.which("python3") or shutil.which("python") or "python", *words]
        name = os.path.basename(words[1] if len(words) > 1 and words[1].endswith(".py") else words[0])
        try:
            done = subprocess.run([*words, str(path)], capture_output=True, text=True, errors="replace", timeout=LIMIT, cwd=path.parent, env={**os.environ, "SLIC3R_PP_OUTPUT_NAME": str(path)},
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValueError(f"The script {name} cannot be run: {exc}") from None
        if done.returncode:
            raise ValueError(f"The script {name} failed: {((done.stderr or done.stdout).strip() or str(done.returncode))[-600:]}")
        if not path.is_file() or not path.stat().st_size:
            raise ValueError(f"The script {name} left no file")


def window(win) -> None:
    from PySide6.QtWidgets import QPlainTextEdit

    import extras
    from ui import theme
    from ui.widgets import Card, SwitchRow
    data = {"on": True, "scripts": [], **extras.load(NAME)}
    card = Card("Scripts after the slicing", "Your own programs, run on each G-code file saved or sent, one on each line. The path of the file is added at the end. Only write here programs that you trust.", "bolt")
    use = SwitchRow("Run them", "A file is not sent when one of them fails.", bool(data["on"]))
    card.body.addWidget(use)
    box = QPlainTextEdit("\n".join(data["scripts"]))
    box.setFont(theme.mono_font(12))
    box.setFixedHeight(80)
    box.setAccessibleName("Scripts after the slicing")
    card.body.addWidget(box)

    def store(*_a) -> None:
        data.update(on=use.switch.isChecked(), scripts=box.toPlainText().splitlines())
        try:
            extras.save(NAME, data)
        except OSError as exc:
            win.snackbar.show_message(str(exc))
    use.switch.toggled.connect(store)
    box.textChanged.connect(store)
    win.settings_page.add_card(card)
    win.script_box = box
