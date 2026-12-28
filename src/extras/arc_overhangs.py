"""Flat overhangs held on one side only, printed in the air by arcs that lean on each other."""

TITLE = "Overhangs in arcs, without support"
TIP = "Prints a flat overhang held on one side only without any support: each thread is an arc that leans on the previous one. Experimental: slow, cold and with all the ventilation, and never tried yet with this software. In the support settings."
ASKED = "Cura #14036, 80 votes; asked in every slicer since the demonstrations of 2022"
ORDER = 26
GROUP = "strength"
PLUGIN = True

_P = {"per_object": True}
SETTINGS = (("process", "Support", "Support", [
    ("arc_overhangs", "Overhangs in arcs, without support", False, {"tip": "Experimental. Only flat overhangs wider than the walls; what is held at both ends stays a bridge. The arcs are printed before the walls. Try it on a small part first, with a material that likes the fan, as cold as it still flows.", **_P}),
    ("arc_speed", "Speed of the arcs", 5.0, {"unit": "mm/s", "lo": 0.5, "hi": 100, "advanced": True, "tip": "5 mm/s is what the author of the method used with PLA. Slower when the arcs sag.", **_P}),
    ("arc_spacing", "Distance between the arcs", 90.0, {"unit": "%", "lo": 40, "hi": 120, "advanced": True, "tip": "In percent of the nozzle diameter: under 100, each thread presses against the previous one.", **_P}),
    ("arc_reach", "Longest reach of the arcs", 0.0, {"unit": "mm", "lo": 0, "hi": 1000, "advanced": True, "tip": "Farther from the supported edge, the usual supports are used if they are on. 0 = no limit.", **_P}),
]),)

FRENCH = """
Overhangs in arcs, without support => Surplombs en arcs, sans support
Prints a flat overhang held on one side only without any support: each thread is an arc that leans on the previous one. Experimental: slow, cold and with all the ventilation, and never tried yet with this software. In the support settings. => Imprime sans aucun support un surplomb plat tenu d'un seul côté : chaque fil est un arc qui s'appuie sur le précédent. Expérimental : lent, froid et ventilation à fond, et jamais encore essayé avec ce logiciel. Dans les réglages des supports.
Experimental. Only flat overhangs wider than the walls; what is held at both ends stays a bridge. The arcs are printed before the walls. Try it on a small part first, with a material that likes the fan, as cold as it still flows. => Expérimental. Seulement les surplombs plats plus larges que les parois ; ce qui est tenu aux deux bouts reste un pont. Les arcs sont imprimés avant les parois. Essayez d'abord sur une petite pièce, avec une matière qui supporte bien le ventilateur, aussi froide qu'elle coule encore.
Speed of the arcs => Vitesse des arcs
5 mm/s is what the author of the method used with PLA. Slower when the arcs sag. => 5 mm/s est la valeur utilisée par l'auteur de la méthode avec du PLA. Moins vite si les arcs s'affaissent.
Distance between the arcs => Écart entre les arcs
In percent of the nozzle diameter: under 100, each thread presses against the previous one. => En pourcentage du diamètre de buse : sous 100, chaque fil appuie contre le précédent.
Longest reach of the arcs => Plus longue portée des arcs
Farther from the supported edge, the usual supports are used if they are on. 0 = no limit. => Plus loin du bord soutenu, les supports habituels sont utilisés s'ils sont activés. 0 = sans limite.
"""
