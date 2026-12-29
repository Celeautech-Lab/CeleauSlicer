#!/usr/bin/env python3
"""Pictures of the windows for the documentation, all made from invented parts and simulated printers.

  python tools/pictures.py [NAME…]       writes media/NAME.png; all of them without a name

It needs a screen with OpenGL. Without one: xvfb-run -s "-screen 0 1600x1200x24 +extension GLX" python tools/pictures.py
Each picture starts from an empty configuration in a temporary folder: yours is not read nor changed.
"""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]
SIZE = (1440, 900)


class Scene:
    """The application with a described printer and nothing else."""

    def __init__(self, **printer):
        self.dir = Path(tempfile.mkdtemp())
        for k in ("XDG_CONFIG_HOME", "APPDATA", "HOME"):
            os.environ[k] = str(self.dir)
        import settings
        from slicer import profiles
        settings.save_language("en")
        settings.save_transition("PAUSE")
        settings.save_options(filament_price_per_kg=20.0, machine_rate_per_h=0.5)
        profiles.save("printer", "My printer", profiles.printer("klipper", "direct", **{"bed_x": 220, "bed_y": 220, "bed_z": 250, "nozzle_diameter": 0.4, **printer}))
        from gui import create_app
        self.app, self.w = create_app(["pictures"])
        self.w.resize(*SIZE)
        self.w.show()
        self.w.ws.set_preset("printer", "My printer")
        self.w.settings_page.set_level("complete")
        self.run(0.4)

    def run(self, seconds: float) -> None:
        end = time.time() + seconds
        while time.time() < end:
            self.app.processEvents()
            time.sleep(0.002)

    def part(self, name: str, *solids, copies: int = 1):
        """A part drawn by the module that an AI uses."""
        from assistant import drawing
        path = self.dir / f"{name}.step"
        drawing.make(list(solids), path)
        self.w.prepare_page.add_files([path])
        self.run(0.2)
        item = self.w.ws.plate.items[-1]
        if copies > 1:
            item.copies = [list(item.copies[0]) for _ in range(copies)]
        return item

    def bracket(self):
        return self.part("Bracket", {"shape": "box", "size": [60, 40, 6], "round_edges": 5}, {"shape": "box", "size": [6, 40, 40], "at": [-27, 0, 0]},
                         {"shape": "prism", "outline": [[0, 0], [26, 0], [0, 26]], "height": 5, "at": [-25, 2.5, 5], "turn": [90, 0, 0]},
                         {"shape": "cylinder", "action": "cut", "diameter": 5.5, "height": 10, "at": [16, 11, -1]},
                         {"shape": "cylinder", "action": "cut", "diameter": 5.5, "height": 10, "at": [16, -11, -1]})

    def spacer(self, copies: int = 3):
        return self.part("Spacer", {"shape": "cylinder", "diameter": 24, "height": 20}, {"shape": "cylinder", "action": "cut", "diameter": 12, "height": 24, "at": [0, 0, -2]}, copies=copies)

    def tidy(self) -> None:
        ws = self.w.ws
        ws.project.arrange(ws.plate)
        ws.selection = set()
        ws.commit()
        self.run(0.3)

    def slice(self) -> None:
        self.w.slice_current()
        self.run(0.3)
        while self.w.ws.busy:
            self.run(0.05)
        self.run(0.4)

    def keep(self, name: str, widget=None) -> None:
        self.run(0.5)
        (widget or self.w).grab().save(str(ROOT / "media" / f"{name}.png"))


def prepare() -> None:
    s = Scene()
    b = s.bracket()
    s.spacer()
    s.tidy()
    s.w.ws.select({(b.id, 0)})
    s.keep("prepare")


def simple() -> None:
    s = Scene()
    s.w.settings_page.set_level("simple")
    b, panel = s.bracket(), s.w.prepare_page.simple
    s.run(1.0)
    panel.pick("strong")
    c = s.spacer()
    s.run(1.0)
    s.w.ws.select({(c.id, 0)})
    panel.pick("fit")
    s.tidy()
    s.w.ws.select({(b.id, 0)})
    s.run(1.0)
    s.keep("simple")


def preview() -> None:
    s = Scene()
    s.bracket()
    s.spacer()
    s.tidy()
    s.slice()
    s.w.show_page(1)
    s.keep("preview")


def series() -> None:
    s = Scene(eject_enable=True)
    ws = s.w.ws
    s.w.set_series(True)
    s.bracket()
    s.tidy()
    s.slice()
    ws.add_plate()
    s.spacer(copies=4)
    s.tidy()
    s.slice()
    ws.project.plates[0].count, ws.project.plates[1].count = 6, 3
    ws.commit()
    s.w.go_to(s.w.sequence_page)
    s.keep("series")


def plugins() -> None:
    s = Scene(eject_enable=True)
    s.w.go_to(s.w.plugins_page)
    s.keep("plugins")


def multicolor() -> None:
    s = Scene()
    ws, page = s.w.ws, s.w.prepare_page
    tag = s.part("Tag", {"shape": "box", "size": [70, 40, 4], "round_edges": 6}, {"shape": "cylinder", "action": "cut", "diameter": 6, "height": 8, "at": [-28, 0, -2]})
    logo = s.part("Star", {"shape": "prism", "outline": [[0, 14], [3.6, 4.4], [13.3, 4.3], [5.7, -1.9], [8.2, -11.3], [0, -6], [-8.2, -11.3], [-5.7, -1.9], [-13.3, 4.3], [-3.6, 4.4]], "height": 5})
    ring = s.part("Ring", {"shape": "cylinder", "diameter": 40, "height": 12}, {"shape": "cylinder", "action": "cut", "diameter": 30, "height": 20, "at": [0, 0, -2]})
    ws.add_filament("Generic PLA", "#D62728")
    ws.add_filament("Generic PLA", "#1F77B4")
    tag.copies, logo.copies, ring.copies = [[90.0, 110.0]], [[160.0, 150.0]], [[160.0, 80.0]]
    logo.slot, ring.slot = 1, 2
    ws.commit()
    ws.select({(logo.id, 0)})
    page.show_level("object")
    s.keep("multicolor")


def printer() -> None:
    import fake_printers as fake

    import jobs
    import printers
    s = Scene()
    s.w.resize(1280, 1000)
    one, two = fake.FakeBambu(s.dir), fake.FakeBambu(s.dir, serial="03900A000000001")
    page = s.w.printer_page
    s.w.go_to(page)
    for k, (name, x) in enumerate((("P1S", one), ("A1", two))):
        page.set_link(printers.Link(str(k), "bambu", name, f"127.0.0.1:{x.mqtt.port}", "12345678"))
        page.connect_printer()
        s.run(1.5)
    one.data.update(gcode_state="RUNNING", mc_percent=52, mc_remaining_time=130, layer_num=61, total_layer_num=142, nozzle_temper=219.6, nozzle_target_temper=220, bed_temper=55,
                    bed_target_temper=55, subtask_name="Brackets")
    path = s.dir / "Brackets.gcode"
    path.write_text('; filaments = [{"filament":1,"type":"PLA","color":"#E02020","g":12.0},{"filament":2,"type":"PETG","color":"#20C040","g":4.0}]\n'
                    "; printer_model = Bambu Lab P1S\n; BODYSTART\nG1 X1\n; BODYEND\n", encoding="utf-8")
    jobs.add([jobs.Job(path.name, path.stat().st_size, "Brackets", 40, list(range(1, 41)), list(range(1, 41)), "", [400.0 * k for k in range(1, 41)], [])])
    page.set_file(path)
    page.disconnect_printer()
    s.run(0.3)
    page.select("0")
    page.disconnect_printer()
    page.connect_printer()
    page.sessions["1"].open()
    s.run(3)
    page.camera_card.hide()                      # a simulated printer has no picture
    s.keep("printer")


def help_tab() -> None:
    s = Scene()
    view = s.w.help_page.view
    s.w.show_help("scarf")
    view.find("seam")
    s.keep("help_tab")


def tour() -> None:
    s = Scene()
    s.w.tour.start()
    s.w.tour.go(2)
    s.keep("tour")


def rings() -> None:
    from PySide6.QtCore import QPointF
    s = Scene()
    b, view = s.bracket(), s.w.prepare_page.view
    s.tidy()
    s.w.ws.select({(b.id, 0)})
    x, y = b.copies[0]
    view.fit([x - 45, y - 45, 0], [x + 45, y + 45, 45])
    s.run(0.3)
    g = view.gizmo
    ring = g.screen(g.rings(g.target())[2])
    g.press(QPointF(*ring[62]))
    g.move(QPointF(*ring[69]))
    s.keep("rings", view)


ALL = {f.__name__: f for f in (prepare, simple, preview, series, plugins, multicolor, printer, help_tab, tour, rings)}

if __name__ == "__main__":
    if sys.argv[1:2] == ["--one"]:
        ALL[sys.argv[2]]()
        sys.stdout.flush()
        os._exit(0)                              # the simulated printers are still listening
    for wanted in sys.argv[1:] or ALL:           # each one in its own program: nothing is left from the one before
        if wanted not in ALL:
            sys.exit(f"unknown picture: {wanted} (known: {', '.join(ALL)})")
        done = subprocess.run([sys.executable, "-W", "ignore", __file__, "--one", wanted])
        print(wanted, "ok" if done.returncode == 0 else "FAILED")
