"""Brick layers: every other inner wall is shifted up by half a layer, so that the joints between layers do not line up.

Written from the published idea alone (staggered beads, as bricks in a wall), with the geometry of this engine:
engine/src/brick.h. The strength it brings is not known for a given machine: the bars of the engineer mode measure it.
"""

TITLE = "Brick layers"
TIP = "Every other inner wall is shifted up by half a layer, like bricks: the joints between the layers no longer line up. Needs two walls at least. In the wall settings."
ASKED = "PrusaSlicer #1823, OrcaSlicer #7282, Cura #18353"
ORDER = 5
GROUP = "strength"
PLUGIN = True

SETTINGS = (("process", "Strength", "Walls", [
    ("brick_layers", "Walls laid like bricks", False, {"per_object": True,
     "tip": "Made to resist better between the layers: measure it on your own machine, with and without. Walls are printed in two passes, a little slower. "
            "Patents are discussed around this pattern, mostly in the United States: check before you sell parts made this way there."}),
]),)

FRENCH = """
Brick layers => Couches en briques
Every other inner wall is shifted up by half a layer, like bricks: the joints between the layers no longer line up. Needs two walls at least. In the wall settings. => Une paroi intérieure sur deux est décalée d'une demi-couche vers le haut, comme des briques : les joints entre couches ne sont plus alignés. Il faut au moins deux parois. Dans les réglages des parois.
Walls laid like bricks => Parois posées en briques
Made to resist better between the layers: measure it on your own machine, with and without. Walls are printed in two passes, a little slower. Patents are discussed around this pattern, mostly in the United States: check before you sell parts made this way there. => Fait pour mieux résister entre les couches : mesurez-le sur votre machine, avec et sans. Les parois sont imprimées en deux passes, un peu plus lentement. Des brevets sont discutés autour de ce motif, surtout aux États-Unis : vérifiez avant d'y vendre des pièces faites ainsi.
Brick layers are not made with several filaments: this plate is printed without them => Les couches en briques ne se font pas avec plusieurs filaments : ce plateau est imprimé sans elles
Brick layers need two walls at least => Les couches en briques demandent au moins deux parois
"""


def problems(project, plate):
    configs = [project.item_config(plate, i) for i in plate.items if i.kind == "part"]
    wanted = [c for c in configs if c.get("brick_layers")]
    if wanted and len(project.used_slots(plate)) > 1:
        return ["Brick layers are not made with several filaments: this plate is printed without them"]
    if any(c["wall_count"] < 2 for c in wanted):
        return ["Brick layers need two walls at least"]
    return []
