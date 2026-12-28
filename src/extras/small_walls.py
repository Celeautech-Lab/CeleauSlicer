"""Small holes and small contours printed slower: rounder holes, less melted tips."""

from __future__ import annotations

TITLE = "Small contours slower"
TIP = "On a small circle the plastic is pulled inwards and has no time to cool: holes come out too small and oval. Slows the walls of the holes and pins under a radius that you choose. Speed tab."
ASKED = "Bambu Studio #2221, Cura #4991; standard in PrusaSlicer and OrcaSlicer"
ORDER = 9
GROUP = "quality"

SETTINGS = (("process", "Speed", "Speeds", [
    ("small_speed", "Small contours", 100.0, {"per_object": True, "unit": "%", "lo": 5, "hi": 100, "tip": "Share of the speed of the walls kept on small contours. 100 = not slowed; 50 is a good start."}),
    ("small_radius", "Small contours up to a radius of", 6.5, {"per_object": True, "advanced": True, "unit": "mm", "lo": 0, "hi": 100}),
]),)

FRENCH = """
Small contours slower => Petits contours plus lents
On a small circle the plastic is pulled inwards and has no time to cool: holes come out too small and oval. Slows the walls of the holes and pins under a radius that you choose. Speed tab. => Sur un petit cercle, le plastique est tiré vers l'intérieur et n'a pas le temps de refroidir : les trous sortent trop petits et ovales. Ralentit les parois des trous et des pions sous un rayon que vous choisissez. Onglet Vitesse.
Small contours => Petits contours
Share of the speed of the walls kept on small contours. 100 = not slowed; 50 is a good start. => Part de la vitesse des parois gardée sur les petits contours. 100 = pas ralenti ; 50 est un bon départ.
Small contours up to a radius of => Petits contours jusqu'à un rayon de
"""
