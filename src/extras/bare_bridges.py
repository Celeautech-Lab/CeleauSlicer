"""No support under the lines held at both ends."""

TITLE = "No support under the bridges"
TIP = "Leaves without support the spans held at both ends, up to a length you choose. What hangs on one side only is still supported. In the support settings."
ASKED = "Cura #6520"
ORDER = 25
GROUP = "strength"

_P = {"per_object": True}
SETTINGS = (("process", "Support", "Support", [
    ("support_skip_bridges", "Leave the bridges without support", False, {"tip": "Less support to remove, but the underside of a bridge sags a little: try yours with a test piece.", **_P}),
    ("support_bridge_max", "Longest bridge without support", 15.0, {"unit": "mm", "lo": 0, "hi": 200, **_P}),
]),)

FRENCH = """
No support under the bridges => Pas de support sous les ponts
Leaves without support the spans held at both ends, up to a length you choose. What hangs on one side only is still supported. In the support settings. => Laisse sans support les portées tenues aux deux bouts, jusqu'à une longueur choisie. Ce qui ne tient que d'un côté reste supporté. Dans les réglages des supports.
Leave the bridges without support => Laisser les ponts sans support
Less support to remove, but the underside of a bridge sags a little: try yours with a test piece. => Moins de support à enlever, mais le dessous d'un pont s'affaisse un peu : essayez avec une pièce de test.
Longest bridge without support => Plus long pont sans support
"""
