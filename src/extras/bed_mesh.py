"""Picture of the flatness of the bed, from the last mesh measured by a Klipper printer."""

TITLE = "Flatness of the bed"
TIP = "Shows the last bed mesh of a Klipper printer in relief colors, with its highest and lowest points: is the bed straight, tilted or warped? A button on the Printer page opens it. Only reads, the printer does not move."
ASKED = "Bambu Studio: showing the levelling result to adjust the screws"
ORDER = 33
GROUP = "comfort"
PLUGIN = True

FRENCH = """
Flatness of the bed => Planéité du plateau
Shows the last bed mesh of a Klipper printer in relief colors, with its highest and lowest points: is the bed straight, tilted or warped? A button on the Printer page opens it. Only reads, the printer does not move. => Montre le dernier palpage d'une imprimante Klipper en couleurs de relief, avec ses points haut et bas : le plateau est-il droit, incliné ou voilé ? Un bouton de la page Imprimante l'ouvre. Lecture seule, l'imprimante ne bouge pas.
Flatness of the bed… => Planéité du plateau…
Connect a Klipper printer first => Connectez d'abord une imprimante Klipper
This printer has no bed mesh in memory: measure one, or load a saved one, then try again => Cette imprimante n'a pas de palpage en mémoire : lancez-en un, ou chargez-en un, puis réessayez
{0} mm between the highest and the lowest point => {0} mm entre le point le plus haut et le plus bas
Highest: {0}. Lowest: {1} => Le plus haut : {0}. Le plus bas : {1}
front left => avant gauche
front centre => avant centre
front right => avant droite
middle left => milieu gauche
middle centre => milieu centre
middle right => milieu droite
back left => arrière gauche
back centre => arrière centre
back right => arrière droite
Tilt {0} mm, what is left once it is removed {1} mm => Inclinaison {0} mm, reste une fois l'inclinaison enlevée {1} mm
Mostly tilted: the screws, or an automatic levelling of the gantry, can correct it => Surtout incliné : les vis, ou un réglage automatique du portique, peuvent le corriger
Mostly warped: the screws cannot correct it, the mesh does => Surtout voilé : les vis ne peuvent pas le corriger, le palpage s'en charge
Flat enough for a normal first layer => Assez plat pour une première couche normale
A Klipper printer is connected => Une imprimante Klipper est connectée
"""


def suits(seen: dict) -> str | None:
    return "A Klipper printer is connected" if "moonraker" in seen["links"] else None


FLAT = 0.15         # mm


def read(answer: dict) -> tuple | None:
    """(heights, x0, y0, x1, y1): row 0 at the front. None without a mesh."""
    import numpy as np
    mesh = ((answer or {}).get("status") or {}).get("bed_mesh") or {}
    rows = mesh.get("probed_matrix") or []
    try:
        z = np.array(rows, float)
        if z.ndim != 2 or min(z.shape) < 2 or not np.isfinite(z).all():
            return None
        return z, *map(float, mesh["mesh_min"][:2]), *map(float, mesh["mesh_max"][:2])
    except (ValueError, KeyError, TypeError):
        return None


def judge(z) -> dict:
    """Range, places of the extremes, part of the tilt and what is left without it."""
    import numpy as np
    ny, nx = z.shape
    y, x = np.mgrid[0:1:ny * 1j, 0:1:nx * 1j]
    a = np.c_[x.ravel(), y.ravel(), np.ones(z.size)]
    k = np.linalg.lstsq(a, z.ravel(), rcond=None)[0]
    plane = (a @ k).reshape(z.shape)

    def place(i):
        r, c = divmod(int(i), nx)
        return f"{('front', 'middle', 'back')[min(2, 3 * r // ny)]} {('left', 'centre', 'right')[min(2, 3 * c // nx)]}"
    return {"range": float(np.ptp(z)), "high": place(z.argmax()), "low": place(z.argmin()), "tilt": float(np.ptp(plane)), "rest": float(np.ptp(z - plane))}


def window(win):
    import numpy as np
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage, QPixmap
    from ui import dialogs
    from ui.viewport import ramp
    from ui.widgets import Button, label
    page = win.printer_page

    def ask() -> None:
        s = page.now
        if s is None or not s.ready or s.link.kind != "moonraker":
            win.snackbar.show_message("Connect a Klipper printer first")
            return
        driver = s.driver
        s.run(lambda _tick: driver.call("POST", "/printer/objects/query", {"objects": {"bed_mesh": None}}),
              lambda answer, error: dialogs.error(win, "Flatness of the bed", str(error)) if error is not None else show(read(answer)))

    def show(found) -> None:
        if found is None:
            dialogs.info(win, "Flatness of the bed", "This printer has no bed mesh in memory: measure one, or load a saved one, then try again")
            return
        z, x0, y0, x1, y1 = found
        q = judge(z)
        dlg = dialogs.Dialog(win, "Flatness of the bed", "flat", width=520)
        # Smooth picture: the points of the probe joined by straight lines.
        w = 400
        h = max(80, min(460, round(w * (y1 - y0) / max(1e-6, x1 - x0))))
        gx, gy = np.linspace(0, z.shape[1] - 1, w), np.linspace(z.shape[0] - 1, 0, h)
        i, j = np.minimum(gy.astype(int), z.shape[0] - 2), np.minimum(gx.astype(int), z.shape[1] - 2)
        fy, fx = (gy - i)[:, None], (gx - j)[None]
        s = z[i][:, j] * (1 - fy) * (1 - fx) + z[i + 1][:, j] * fy * (1 - fx) + z[i][:, j + 1] * (1 - fy) * fx + z[i + 1][:, j + 1] * fy * fx
        rgb = np.ascontiguousarray(ramp(((s - z.min()) / max(1e-9, np.ptp(z))).ravel()).reshape(h, w, 3).astype(np.uint8))
        picture = label("")
        picture.setAlignment(Qt.AlignmentFlag.AlignCenter)
        picture.setAccessibleName("Flatness of the bed")
        picture.setPixmap(QPixmap.fromImage(QImage(rgb.data, w, h, 3 * w, QImage.Format.Format_RGB888).copy()))
        dlg.body.addWidget(picture)
        dlg.body.addWidget(label(f"{q['range']:.3f} mm between the highest and the lowest point", "Strong"))
        dlg.body.addWidget(label(f"Highest: {q['high']}. Lowest: {q['low']}", "Muted"))
        dlg.body.addWidget(label(f"Tilt {q['tilt']:.3f} mm, what is left once it is removed {q['rest']:.3f} mm", "Muted"))
        dlg.body.addWidget(label("Flat enough for a normal first layer" if q["range"] <= FLAT else "Mostly tilted: the screws, or an automatic levelling of the gantry, can correct it"
                                 if q["tilt"] > q["rest"] else "Mostly warped: the screws cannot correct it, the mesh does", "Muted", wrap=True))
        dlg.add_button("close", "Close", "filled", default=True)
        dlg.exec()
    button = Button("Flatness of the bed…", "flat", "text")
    button.clicked.connect(ask)
    page.tools.addWidget(button)
    win.show_mesh = show
