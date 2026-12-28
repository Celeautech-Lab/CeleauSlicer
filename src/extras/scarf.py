"""Bevelled seam: the outer wall starts and ends in a slope, the two ends overlap instead of meeting at one point."""

TITLE = "Bevelled seam"
TIP = "On round and smooth walls, the line starts by rising from nothing and ends by thinning over its own start: no more vertical line to feel. Sharp corners keep the usual seam, better hidden there. In the seam settings."
ASKED = "The most praised option of OrcaSlicer (scarf seam)"
ORDER = 11
GROUP = "quality"

_P = {"per_object": True}
SETTINGS = (("process", "Quality", "Seam", [
    ("scarf_seam", "Bevelled seam on smooth walls", False, {"tip": "Needs a well set pressure advance and flow: otherwise the slope shows more than the seam it replaces.", **_P}),
    ("scarf_length", "Length of the bevel", 12.0, {"unit": "mm", "lo": 2, "hi": 100, "advanced": True, **_P}),
    ("scarf_angle", "Sharp corner from", 35.0, {"unit": "°", "lo": 5, "hi": 180, "advanced": True, "tip": "Above this angle at the seam, the usual seam is kept.", **_P}),
]),)

FRENCH = """
Bevelled seam => Couture en biseau
On round and smooth walls, the line starts by rising from nothing and ends by thinning over its own start: no more vertical line to feel. Sharp corners keep the usual seam, better hidden there. In the seam settings. => Sur les parois rondes et lisses, la ligne commence en montant depuis rien et finit en s'amincissant sur son propre début : plus de trait vertical au toucher. Les angles vifs gardent la couture habituelle, mieux cachée là. Dans les réglages de couture.
Bevelled seam on smooth walls => Couture en biseau sur les parois lisses
Needs a well set pressure advance and flow: otherwise the slope shows more than the seam it replaces. => Demande un pressure advance et un débit bien réglés : sinon la pente se voit plus que la couture qu'elle remplace.
Length of the bevel => Longueur du biseau
Sharp corner from => Angle vif à partir de
Above this angle at the seam, the usual seam is kept. => Au-dessus de cet angle à la couture, la couture habituelle est gardée.
"""
