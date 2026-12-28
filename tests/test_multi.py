"""Several filaments in one part: slicing, changes, purge, project file, interface."""
import collections
import math
import os
import re
import sys
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]

from slicer import engine, job, mesh_io, multi, profiles, schema, solids  # noqa: E402
from slicer.project import Item, Plate, Project, ProjectError  # noqa: E402
from test_project import Base  # noqa: E402

box = solids.box
AREA = math.pi * 1.75 ** 2 / 4


def read(gcode):
    """Reads the G-code again without the engine: volume per tool, per (Z, tool, line type), and changes."""
    out = {"volume": collections.Counter(), "layer": collections.Counter(), "changes": [], "outside": []}
    body = False
    x = y = z = 0.0
    tool, role = None, ""
    for line in gcode.splitlines():
        body = body or line.startswith("; BODYSTART")
        body = body and not line.startswith("; BODYEND")
        role = line[6:] if line.startswith(";TYPE:") else role
        if body and (m := re.match(r"T(\d+)", line)):
            if tool not in (None, int(m[1])):
                out["changes"].append((round(z, 3), tool, int(m[1])))
            tool = int(m[1])
        if not body or not re.match(r"G[01] ", line):
            continue
        v = {k: float(a) for k, a in re.findall(r"([XYZE])(-?[\d.]+)", line)}
        new = v.get("X", x), v.get("Y", y), v.get("Z", z)
        if v.get("E", 0) > 0 and new[:2] != (x, y):
            out["volume"][tool] += v["E"] * AREA
            out["layer"][round(new[2], 3), tool, role] += v["E"] * AREA
        if not (0 <= new[0] <= 220 and 0 <= new[1] <= 220):
            out["outside"].append(line)
        x, y, z = new
    return out


class Multi(Base):
    def project(self, slots=2, system="firmware", process=None, kinds=("Generic PLA",) * 4):
        p = Project({"printer": profiles.printer("klipper", "direct", bed_x=220, bed_y=220, bed_z=250, nozzle_diameter=0.4),
                     "process": {"top_shell_layers": 3, "bottom_shell_layers": 3, **(process or {})}, "filament": profiles.get("filament", kinds[0])})
        chosen = next(s for s in multi.SYSTEMS if s["id"] == system)
        p.config["printer"].update(multi.system_values(chosen, "klipper"))
        colors = ("#FFFFFF", "#D62728", "#1F77B4", "#1A1A1A")
        p.color = colors[0]
        p.extra = [{"preset": kinds[k], "config": profiles.get("filament", kinds[k]), "color": colors[k]} for k in range(1, slots)]
        return p

    def part(self, p, *bodies):
        """One part made of (triangles, filament)."""
        item = Item("part", p.add_mesh(np.concatenate([t for t, _s in bodies])), bodies=[[f"b{k}", len(t), s] for k, (t, s) in enumerate(bodies)])
        item.slot = bodies[0][1]
        p.plates[0].items.append(item)
        return item

    def slice(self, p):
        self.assertTrue(p.arrange(p.plates[0]))
        self.assertEqual(p.problems(p.plates[0]), [])
        r = job.slice_plate(p, p.plates[0])
        return r, read(p.plates[0].gcode)

    # ------------------------------------------------------------ slicing
    def test_stacked_bodies_change_once(self):
        p = self.project()
        self.part(p, (box(20, 20, 2), 0), (box(20, 20, 2, (0, 0, 2)), 1))
        r, g = self.slice(p)
        self.assertEqual([(a, b) for _z, a, b in g["changes"]], [(0, 1)])
        self.assertEqual((r.changes, r.first_slot, r.last_slot, g["outside"]), (1, 0, 1, []))
        for (z, tool, role), _v in g["layer"].items():
            if role not in ("Prime tower", "Skirt/Brim"):
                self.assertEqual(tool, 0 if z <= 2.001 else 1, (z, role))

    def test_side_by_side_bodies_fill_the_section(self):
        one, two = self.project(1), self.project(2)
        self.part(one, (box(24, 12, 3), 0))
        self.part(two, (box(12, 12, 3), 0), (box(12, 12, 3, (12, 0, 0)), 1))
        for p in (one, two):
            p.config["process"].update(infill_density=100, skirt_loops=0)
        _r, a = self.slice(one)
        r, b = self.slice(two)
        tower = sum(v for (_z, _t, role), v in b["layer"].items() if "ower" in role)
        self.assertGreater(tower, 0)
        self.assertAlmostEqual((sum(b["volume"].values()) - tower) / sum(a["volume"].values()), 1, delta=0.03)
        own = [sum(v for (_z, t, role), v in b["layer"].items() if t == k and "ower" not in role) for k in (0, 1)]
        self.assertAlmostEqual(own[0] / sum(own), 0.5, delta=0.02)
        self.assertLessEqual(r.changes, len(r.layers))                  # one per layer: the last filament starts the next one

    def test_painted_face_and_band(self):
        p = self.project(3)
        i = self.part(p, (box(20, 20, 10), 0))
        tri = p.geometry(i)
        front = next(k for k, t in enumerate(tri) if np.allclose(t[:, 0], tri[..., 0].max()))
        self.assertTrue(p.fill_surface(i, front, 1))
        i.bands = [[8, 10, 2]]
        _r, g = self.slice(p)
        walls = collections.defaultdict(set)
        for (z, tool, role), v in g["layer"].items():
            if "erimeter" in role and v > 0.05:
                walls[z].add(tool)
        self.assertEqual(walls[5.0], {0, 1})
        self.assertIn(2, walls[9.0])
        self.assertNotIn(0, walls[9.0])

    def test_filament_of_a_function(self):
        p = self.project(process={"infill_filament": 2, "infill_density": 20})
        self.part(p, (box(20, 20, 5), 0))
        _r, g = self.slice(p)
        for (_z, tool, role), _v in g["layer"].items():
            if "erimeter" in role:
                self.assertEqual(tool, 0)
            if role == "Internal infill":
                self.assertEqual(tool, 1)

    def test_purge_volume_is_really_printed(self):
        p = self.project()
        self.part(p, (box(15, 15, 1), 0), (box(15, 15, 1, (0, 0, 1)), 1))
        p.flush = {"0-1": 333.0}
        _r, g = self.slice(p)
        z = min(z for (z, t, _role) in g["layer"] if t == 1)
        tower = sum(v for (zz, t, role), v in g["layer"].items() if role == "Prime tower" and t == 1 and zz == z)
        self.assertGreaterEqual(tower, 333 * 0.99)

    def test_one_filament_writes_the_same_file(self):
        """The settings of the changes leave no trace in the file of an ordinary part."""
        a, b = self.project(1), self.project(1, "happy_hare", {"tower_width": 80, "paint_depth": 3})
        for p in (a, b):
            self.part(p, (box(15, 15, 2), 0))
            self.slice(p)
        same = [re.sub(r"\d{4}-\d\d-\d\d.*", "", p.plates[0].gcode) for p in (a, b)]
        self.assertEqual(*same)
        self.assertNotRegex(same[0], r"(?m)^T\d|filament_changes")

    def test_every_system_writes_its_change(self):
        for s in multi.SYSTEMS:
            with self.subTest(s["id"]):
                p = self.project(2, s["id"])
                self.part(p, (box(15, 15, 1), 0), (box(15, 15, 1, (0, 0, 1)), 1))
                self.slice(p)
                body = p.plates[0].gcode.partition("; BODYSTART")[2]
                self.assertNotRegex(body, r"\{(next|previous|flush|lift|change|layer)_")
                wanted = {"manual": r"(?m)^PAUSE|^M600|^M0"}.get(s["id"], r"(?m)^\s*T1\b")
                self.assertRegex(body, wanted)

    def test_changes_are_as_few_as_possible(self):
        p = self.project(3)
        self.part(p, (box(8, 12, 2), 0), (box(8, 12, 2, (8, 0, 0)), 1), (box(8, 12, 2, (16, 0, 0)), 2))
        r, g = self.slice(p)
        layers = len({z for z, _t, _r in g["layer"]})
        self.assertEqual(r.changes, 2 * layers)                 # three filaments: two changes, never three

    # ------------------------------------------------------------ project
    def test_saved_and_opened_again(self):
        p = self.project(3)
        i = self.part(p, (box(20, 20, 10), 0), (box(10, 10, 5, (0, 0, 10)), 2))
        p.fill_surface(i, 0, 1)
        p.brush(i, 1, tuple(p.geometry(i)[0].mean(0)), 2.0, (0, 0, -1))
        i.bands, p.flush, p.plates[0].tower = [[2, 3, 1]], {"0-1": 120.0}, [10.0, 20.0]
        path = self.dir / "a.celeau"
        p.save(path)
        q = Project.load(path)
        j = q.plates[0].items[0]
        self.assertEqual((j.bodies, j.bands, j.colors, bytes(j.faces)), (i.bodies, i.bands, i.colors, bytes(i.faces)))
        self.assertEqual((q.flush, q.color, q.extra, q.plates[0].tower), (p.flush, p.color, p.extra, p.plates[0].tower))
        self.assertEqual(p.slice_key(p.plates[0]), q.slice_key(q.plates[0]))
        with zipfile.ZipFile(path) as z:
            names = {n: z.read(n) for n in z.namelist()}
        names["project.json"] = names["project.json"].replace(b"#D62728", b"red;G28")
        with zipfile.ZipFile(path, "w") as z:
            for n, data in names.items():
                z.writestr(n, data)
        try:                                                    # refused, or replaced by a real color
            self.assertTrue(all(multi.valid_color(f["color"]) for f in Project.load(path).filaments))
        except ProjectError:
            pass

    def test_removed_filament(self):
        p = self.project(3)
        i = self.part(p, (box(20, 20, 10), 1), (box(10, 10, 5, (0, 0, 10)), 2))
        p.flush = {"0-1": 5.0, "0-2": 7.0}
        p.remove_filament(1)
        self.assertEqual([b[2] for b in i.bodies], [0, 1])
        self.assertEqual((len(p.filaments), p.flush), (2, {"0-1": 7.0}))

    def test_assemble_and_split(self):
        p = self.project(2)
        for k, x in enumerate((60, 80)):
            p.plates[0].items.append(Item(f"i{k}", p.add_mesh(box(10, 10, 4)), copies=[[x, 60]], slot=k))
        one = p.assemble(p.plates[0], list(p.plates[0].items))
        self.assertEqual([b[2] for b in one.bodies], [0, 1])
        self.assertAlmostEqual(float(p.size(one)[0]), 30, places=3)
        self.assertEqual([i.slot for i in p.split(p.plates[0], one)], [0, 1])

    # ------------------------------------------------------------ files
    def test_colors_of_a_3mf(self):
        v = "".join(f'<vertex x="{x}" y="{y}" z="{z}"/>' for x, y, z in ((0, 0, 0), (10, 0, 0), (0, 10, 0), (0, 0, 10)))
        t = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"{x}/>' for (a, b, c), x in zip(
            ((0, 2, 1), (0, 1, 3), (1, 2, 3), (0, 3, 2)), ("", "", ' pid="1" p1="1"', "")))
        with zipfile.ZipFile(self.dir / "c.3mf", "w") as z:
            z.writestr("3D/3dmodel.model", f"""<model unit="millimeter" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"><resources>
                <basematerials id="1"><base name="White" displaycolor="#FFFFFF"/><base name="Red" displaycolor="#FF0000FF"/></basematerials>
                <object id="2" type="model" pid="1" pindex="0"><mesh><vertices>{v}</vertices><triangles>{t}</triangles></mesh></object></resources>
                <build><item objectid="2"/></build></model>""")
        m = mesh_io.read(self.dir / "c.3mf")[0]
        self.assertEqual([c for _n, c in m.palette], ["#FFFFFF", "#FF0000"])
        self.assertEqual(list(m.colors), [0, 0, 1, 0])

    def test_purge_volumes(self):
        c = profiles.get("filament", "Generic PLA")
        white, black = {"color": "#FFFFFF", "config": c}, {"color": "#000000", "config": c}
        self.assertGreater(multi.purge_volume(black, white), multi.purge_volume(white, black))
        self.assertLess(multi.purge_volume(white, white), multi.purge_volume(white, black))

    def test_series_knows_the_loaded_filament(self):
        """Every part starts with its own filament, whatever the one before ended with."""
        p = self.project()
        self.part(p, (box(15, 15, 1), 0), (box(15, 15, 1, (0, 0, 1)), 1))
        self.slice(p)
        body = p.plates[0].gcode.partition("; BODYSTART")[2]
        first = re.search(r"(?m)^\s*(T\d)|^G1 .*E[\d.]", body)
        self.assertEqual(first[1], "T0")

    def test_warnings(self):
        p = self.project(2, kinds=("Generic PLA", "Generic PETG"))
        i = self.part(p, (box(15, 15, 1), 0), (box(15, 15, 1, (0, 0, 1)), 1))
        p.arrange(p.plates[0])
        text = " ".join(p.problems(p.plates[0]))
        self.assertIn("adhesion must be tested", text)
        p.plates.append(Plate("Other", external=True, gcode="G28", count=1))
        self.assertIn("left in the nozzle", " ".join(p.problems(p.plates[1])))
        spot = multi.tower_spot(p, p.plates[0])
        i.copies = [[spot[0] + 10, spot[1] + 10]]
        p.plates[0].tower = list(spot[:2])
        self.assertIn("overlaps the purge tower", " ".join(p.problems(p.plates[0])))
        try:
            from ui import i18n
        except ImportError:
            return
        old = i18n.language
        try:
            i18n.set_language("fr")
            for q in p.plates:
                for line in p.problems(q):
                    self.assertNotEqual(i18n.tr(line), line)
                    self.assertNotRegex(i18n.tr(line), r"\b(the|and|of|with)\b")
        finally:
            i18n.set_language(old)

    def test_command_line(self):
        import cli
        mesh_io.write_stl(self.dir / "a.stl", box(15, 15, 2))
        mesh_io.write_stl(self.dir / "b.stl", box(15, 15, 2, (0, 0, 2)))
        out = self.dir / "o.gcode"
        args = ["slice", str(self.dir / "a.stl"), str(self.dir / "b.stl"), "-o", str(out), "--firmware", "klipper", "--assemble",
                *(x for kv in ("bed_x=220", "bed_y=220", "bed_z=250", "nozzle_diameter=0.4") for x in ("--set", kv))]
        with mock.patch("sys.stderr"), mock.patch("builtins.print"):
            self.assertEqual(cli.run([*args, "--extra-filament", "Generic PLA:red"]), 1)
            self.assertEqual(cli.run([*args, "--extra-filament", "Generic PLA:#FF0000"]), 0)
        self.assertEqual(len(read(out.read_text())["changes"]), 1)


class Window(Base):
    def test_colors_from_the_interface(self):
        try:
            import PySide6.QtWidgets  # noqa: F401
        except ImportError:
            self.skipTest("PySide6 not installed")
        profiles.save("printer", "P", profiles.printer("klipper", "direct", bed_x=220, bed_y=220, bed_z=250, nozzle_diameter=0.4))
        from gui import create_app
        from ui import dialogs, prepare_page
        from ui.changes_dialog import ChangesDialog
        app, w = create_app(["test"])
        w.show()
        page, ws = w.prepare_page, w.ws
        mesh_io.write_stl(self.dir / "a.stl", box(20, 20, 6))
        mesh_io.write_stl(self.dir / "b.stl", box(10, 10, 4))
        page.add_files([self.dir / "a.stl", self.dir / "b.stl"])
        self.assertEqual(page.view.palette, [])
        ws.add_filament("Generic PETG", "#FF0000")
        ws.add_filament(color="#00FF00")
        app.processEvents()
        a, b = ws.plate.items
        self.assertEqual(len(page.view.palette), 3)
        ws.select({(a.id, 0)})
        ws.set_slot(1)
        self.assertEqual(a.slot, 1)
        page.tool["paint"].click()
        page.brush_mode._buttons["color"].click()
        page.color_tool._buttons["face"].click()
        page.dots.itemAt(2).widget().click()
        page._paint(a.id, (0, 0, 6), False, (0, 0, 1), 0)
        ws.commit()
        self.assertIn(3, set(a.faces))
        page._paint(a.id, (0, 0, 6), True, (0, 0, 1), 0)
        self.assertNotIn(3, set(a.faces))
        page.color_tool._buttons["band"].click()

        def band(d):
            d.result_key = "ok"
        with mock.patch.object(dialogs.Dialog, "exec", band):
            page._paint(a.id, (0, 0, 3), False, (0, 0, 1), 0)
        self.assertEqual(a.bands, [[3.0, 6.0, 2]])
        page.edit_scope("filament", 1)                      # settings of the second filament only
        self.assertEqual(ws.config_of("filament")["filament_type"], "PETG")

        def changes(d):
            d.system.setCurrentIndex(d.system.findData("happy_hare"))
            d.apply()
            d.fields[0, 1].setText("123")
            d.fields[0, 1].editingFinished.emit()
            d.fields[1, 0].setText("9999")
            d.fields[1, 0].editingFinished.emit()
            self.assertTrue(d.error.text())
        with mock.patch.object(ChangesDialog, "exec", changes):
            page.filament_changes()
        self.assertEqual(ws.project.flush, {"0-1": 123.0})
        self.assertIn("MMU", next(s for s in multi.SYSTEMS if s["id"] == "happy_hare")["start"])
        ws.arrange() if hasattr(ws, "arrange") else ws.project.arrange(ws.plate)
        ws.commit()
        old = multi.tower_spot(ws.project, ws.plate)
        ws.move_tower(-3.0, 2.0)
        new = multi.tower_spot(ws.project, ws.plate)
        self.assertAlmostEqual(new[0] - old[0], -3, places=3)
        ws.auto_tower()
        self.assertIsNone(ws.plate.tower)
        ws.slice([ws.plate])
        import time
        end = time.time() + 40
        while ws.busy and time.time() < end:
            app.processEvents()
        w.go(w.preview_page)
        view = w.preview_page
        view.mode.setCurrentIndex(view.mode.findData("slot"))
        app.processEvents()
        self.assertEqual(len(view._slots), 3)
        ws.remove_filament(2)
        ws.undo()
        self.assertEqual(len(ws.project.filaments), 3)
        with mock.patch.object(dialogs, "ask", return_value="part"):
            two = [mesh_io.Model("x", box(5, 5, 5)), mesh_io.Model("y", box(5, 5, 5, (0, 0, 5)))]
            self.assertEqual(len(page._ask_import(Path("s.step"), two)), 1)
        self.assertIsNotNone(prepare_page)
        ws._saved = ws._state()[0]
        w.close()


if __name__ == "__main__":
    unittest.main()
