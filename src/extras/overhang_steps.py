"""Speed and fan that follow how much of the line hangs, instead of a single overhang speed."""

TITLE = "Gradual slow-down on overhangs"
TIP = "Speed and fan follow the share of the line that hangs, by quarters, between those of the wall and those of an overhang. Without it, a line slows down only once its middle is over nothing. In the wall settings."
ASKED = "OrcaSlicer #7026"
ORDER = 20
GROUP = "quality"

SETTINGS = (("process", "Strength", "Walls", [
    ("overhang_gradual", "Overhangs: gradual slow-down", False, {"per_object": True,
     "tip": "A quarter of the line in the air: a third of the way to the overhang speed and fan. Half: two thirds. More: all the way."}),
]),)

FRENCH = """
Gradual slow-down on overhangs => Ralentissement progressif des surplombs
Speed and fan follow the share of the line that hangs, by quarters, between those of the wall and those of an overhang. Without it, a line slows down only once its middle is over nothing. In the wall settings. => Vitesse et ventilation suivent la part de la ligne qui dépasse, par quarts, entre celles de la paroi et celles d'un surplomb. Sans cette option, une ligne ne ralentit que lorsque son milieu est dans le vide. Dans les réglages des parois.
Overhangs: gradual slow-down => Surplombs : ralentissement progressif
A quarter of the line in the air: a third of the way to the overhang speed and fan. Half: two thirds. More: all the way. => Un quart de la ligne dans le vide : un tiers du chemin vers la vitesse et la ventilation des surplombs. La moitié : deux tiers. Plus : tout le chemin.
"""
