"""Z hop made during the travel instead of straight up: the nozzle leaves the line at once, and slow Z axes lose less time."""

TITLE = "Sloped Z hop"
TIP = "The nozzle goes up while it moves instead of rising on the spot: fewer blobs, and less time lost with a slow Z axis. In the retraction settings of the printer."
ASKED = "OrcaSlicer #11200, Cura #15583"
ORDER = 30
GROUP = "quality"
PLUGIN = True

SETTINGS = (("printer", "Printer", "Retraction", [
    ("z_hop_type", "Shape of the Z hop", "straight", {"choices": (("straight", "Straight up"), ("slope", "Sloped")),
     "tip": "Sloped: up during the start of the travel, straight down at its end. Straight as well when the travel is too short for the speed of the Z axis."}),
]),)

FRENCH = """
Sloped Z hop => Z hop en pente
The nozzle goes up while it moves instead of rising on the spot: fewer blobs, and less time lost with a slow Z axis. In the retraction settings of the printer. => La buse monte en se déplaçant au lieu de s'élever sur place : moins de gouttes, et moins de temps perdu avec un axe Z lent. Dans les réglages de rétraction de l'imprimante.
Shape of the Z hop => Forme du Z hop
Straight up => Vertical
Sloped => En pente
Sloped: up during the start of the travel, straight down at its end. Straight as well when the travel is too short for the speed of the Z axis. => En pente : montée au début du déplacement, descente verticale à la fin. Vertical aussi quand le déplacement est trop court pour la vitesse de l'axe Z.
"""
