"""Binary G-code of the Prusa printers."""

from __future__ import annotations

TITLE = "Binary G-code (.bgcode)"
TIP = "Saves a plate or a series as .bgcode, several times smaller: a Prusa MINI, MK4, XL or CORE One receives it faster. A printer and its settings can be read in such a file as well. Choose “Binary G-code” when saving."
ASKED = "OrcaSlicer #3564; standard in PrusaSlicer"
ORDER = 61
GROUP = "comfort"
FILES = "Binary G-code, Prusa (*.bgcode)"

FRENCH = """
Binary G-code (.bgcode) => G-code binaire (.bgcode)
Saves a plate or a series as .bgcode, several times smaller: a Prusa MINI, MK4, XL or CORE One receives it faster. A printer and its settings can be read in such a file as well. Choose “Binary G-code” when saving. => Enregistre un plateau ou une série en .bgcode, plusieurs fois plus petit : une Prusa MINI, MK4, XL ou CORE One le reçoit plus vite. Une imprimante et ses réglages peuvent aussi être lus dans un tel fichier. Choisissez « G-code binaire » à l'enregistrement.
Binary G-code, Prusa (*.bgcode) => G-code binaire, Prusa (*.bgcode)
"""


def written(path) -> None:
    import bgcode
    if path.suffix.lower() == bgcode.SUFFIX:
        raw = path.read_bytes()
        if raw[:4] != bgcode.MAGIC:
            path.write_bytes(bgcode.pack(raw.decode("utf-8", "replace")))
