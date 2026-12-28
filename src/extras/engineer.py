"""Engineer mode: the Lab page, where a material is tested, its results kept, and a strength asked for."""

TITLE = "Engineer mode"
TIP = "The Lab page: test bars for a material and its measured strength, plans of experiments, the history of what was printed and the tests made on real parts. Gives settings for the strength you ask for."
ASKED = "Own need"
ORDER = 5
GROUP = "strength"
PLUGIN = True

FRENCH = """
Engineer mode => Mode ingénieur
The Lab page: test bars for a material and its measured strength, plans of experiments, the history of what was printed and the tests made on real parts. Gives settings for the strength you ask for. => La page Labo : éprouvettes pour une matière et résistance mesurée, plans d'expérience, historique de ce qui a été imprimé et essais faits sur de vraies pièces. Donne les réglages pour la résistance demandée.
"""


def was_on() -> bool:
    """Before the plugins, it was one of the three levels of the settings."""
    import extras
    import settings
    return extras.DEFAULT or settings.load_options()["engineer_mode"]


def window(win) -> None:
    from ui.lab_page import LabPage
    page = win.lab_page = LabPage(win.ws)
    win.lab_button = win.add_page(page, "Lab", "lab")
    page.plates_added.connect(lambda: win.show_page(0))
    page.bench_wanted.connect(lambda: (win.show_page(0), win.prepare_page.test_bench()))
