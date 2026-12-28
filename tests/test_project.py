"""Import, profiles, project file and complete G-code."""
import json
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]

import gcode_meta  # noqa: E402
import sequencer  # noqa: E402
import series  # noqa: E402
import shapes  # noqa: E402
from plan import ExecutionPlan, PlanItem  # noqa: E402
from slicer import job, mesh_io, profiles, schema  # noqa: E402
from slicer.project import Item, Plate, Project, ProjectError  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self._env = {k: os.environ.get(k) for k in ("XDG_CONFIG_HOME", "APPDATA", "HOME")}
        for k in self._env:
            os.environ[k] = str(self.dir / "config")

    def tearDown(self):
        for k, v in self._env.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        self._tmp.cleanup()

    def project(self):
        p = Project({"printer": profiles.printer("klipper", "direct", bed_x=220, bed_y=220, bed_z=250, nozzle_diameter=0.4),
                     **{s: profiles.get(s, profiles.names(s)[0]) for s in ("filament", "process")}})
        a = Item("Bracket", p.add_mesh(shapes.box(20, 30, 4)), copies=[[60, 60], [100, 60]])
        b = Item("Pin", p.add_mesh(shapes.cylinder(5, 12)), copies=[[60, 100]], rotation=[90, 0, 15], scale=[1, 1, -1.5],
                 overrides={"infill_density": 40.0, "release_temperature": 25})
        p.plates = [Plate("First", [a], count=3, pauses={5: "PAUSE"}, stops=[[7, 12, 101.5, 99.0, "M600"]]), Plate("Second", [b], {"wall_count": 4}, count=2)]
        p.cycles = 4
        p.transition = {"name": "Belt", "gcode": "G1 Z20\nEJECT T={RELEASE_TEMP} H={PART_HEIGHT}", "duration_s": 90.0}
        return p


class Import(Base):
    def test_stl_binary_and_ascii(self):
        tri = shapes.box(10, 20, 30)
        mesh_io.write_stl(self.dir / "a.stl", tri)
        self.assertTrue(np.allclose(mesh_io.load(self.dir / "a.stl")[0][1], tri))
        text = "solid x\n" + "".join("facet normal 0 0 0\nouter loop\n" + "".join(
            f"vertex {p[0]} {p[1]} {p[2]}\n" for p in t) + "endloop\nendfacet\n" for t in tri) + "endsolid x\n"
        (self.dir / "b.stl").write_text(text)
        self.assertTrue(np.allclose(mesh_io.load(self.dir / "b.stl")[0][1], tri))

    def test_obj_quads_and_negative_indices(self):
        (self.dir / "a.obj").write_text("v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\nv 0 0 1\nf -5 -4 -3 -2\nf 1/1 2/2 5/3\nf 2 3 5\nf 3 4 5\nf 4 1 5\n")
        self.assertEqual(len(mesh_io.load(self.dir / "a.obj")[0][1]), 6)

    def test_3mf_units_components_and_transforms(self):
        tri = shapes.box(1, 1, 1).reshape(-1, 3)
        v = "".join(f'<vertex x="{a}" y="{b}" z="{c}"/>' for a, b, c in tri)
        t = "".join(f'<triangle v1="{i}" v2="{i+1}" v3="{i+2}"/>' for i in range(0, 36, 3))
        xml = f'''<model unit="inch" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"><resources>
        <object id="1" type="model"><mesh><vertices>{v}</vertices><triangles>{t}</triangles></mesh></object>
        <object id="2" name="Twin" type="model"><components><component objectid="1"/><component objectid="1" transform="1 0 0 0 1 0 0 0 1 50 0 0"/></components></object>
        </resources><build><item objectid="2" transform="2 0 0 0 1 0 0 0 1 0 0 0"/></build></model>'''
        with zipfile.ZipFile(self.dir / "a.3mf", "w") as z:
            z.writestr("3D/3dmodel.model", xml)
        (name, got), = mesh_io.load(self.dir / "a.3mf")
        self.assertEqual((name, len(got)), ("Twin", 24))
        self.assertTrue(np.allclose(np.ptp(got.reshape(-1, 3), axis=0), [100 + 50.8, 25.4, 25.4], atol=1e-3))

    @unittest.skipUnless(mesh_io.step_available(), "OpenCASCADE not installed")
    def test_step(self):
        from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
        from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
        from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
        from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer
        body = BRepPrimAPI_MakeBox(30.0, 20.0, 10.0).Shape()
        hole = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(15, 10, -1), gp_Dir(0, 0, 1)), 4.0, 12.0).Shape()
        w = STEPControl_Writer()
        w.Transfer(BRepAlgoAPI_Cut(body, hole).Shape(), STEPControl_AsIs)
        w.Write(str(self.dir / "p.step"))
        (name, tri), = mesh_io.load(self.dir / "p.step")
        self.assertAlmostEqual(shapes.volume(tri) / (6000 - np.pi * 160), 1, delta=0.003)

    def test_unusable_files(self):
        for name, data in (("a.stl", b"hello"), ("b.obj", b"v 1 2 3"), ("c.3mf", b"PK"), ("d.txt", b""), ("e.stl", b"")):
            (self.dir / name).write_bytes(data)
            with self.assertRaises(mesh_io.ModelError, msg=name):
                mesh_io.load(self.dir / name)


class File(Base):
    def test_everything_comes_back(self):
        p = self.project()
        for plate in p.plates:
            job.slice_plate(p, plate)
        p.save(self.dir / "a.celeau")
        q = Project.load(self.dir / "a.celeau")
        self.assertEqual(json.dumps(p.to_json(), sort_keys=True), json.dumps(q.to_json(), sort_keys=True))
        for a, b in zip(p.plates, q.plates):
            self.assertEqual(a.gcode, b.gcode)
            self.assertTrue(q.is_current(b), "a reopened series does not need slicing again")
            for i, j in zip(a.items, b.items):
                self.assertTrue(np.array_equal(p.geometry(i), q.geometry(j)))

    def test_no_local_path_in_the_file(self):
        self.project().save(self.dir / "a.celeau")
        with zipfile.ZipFile(self.dir / "a.celeau") as z:
            self.assertNotIn(str(self.dir), z.read("project.json").decode())

    def test_any_change_requires_slicing_again(self):
        p = self.project()
        plate = p.plates[0]
        job.slice_plate(p, plate)
        self.assertTrue(p.is_current(plate))
        plate.count = 9                         # the quantity does not change the G-code
        self.assertTrue(p.is_current(plate))
        for change in (lambda: plate.items[0].copies[0].__setitem__(0, 61), lambda: p.config["process"].__setitem__("wall_count", 2),
                       lambda: plate.items[0].overrides.__setitem__("top_layers", 9), lambda: plate.pauses.clear()):
            job.slice_plate(p, plate)
            change()
            self.assertFalse(p.is_current(plate))

    def test_bad_files(self):
        (self.dir / "a.celeau").write_bytes(b"nope")
        with zipfile.ZipFile(self.dir / "b.celeau", "w") as z:
            z.writestr("project.json", "{}")
        data = self.project().to_json() | {"version": 99}
        with zipfile.ZipFile(self.dir / "c.celeau", "w") as z:
            z.writestr("project.json", json.dumps(data))
        for name in "abcd":
            with self.assertRaises(ProjectError):
                Project.load(self.dir / f"{name}.celeau")

    def test_shared_model_is_stored_once(self):
        p = Project()
        self.assertEqual(p.add_mesh(shapes.box(5, 5, 5)), p.add_mesh(shapes.box(5, 5, 5, (9, 9, 9))))


class Plates(Base):
    def test_arrange_keeps_everything_apart_and_inside(self):
        p = Project()
        it = [Item(f"i{k}", p.add_mesh(shapes.box(15 + 3 * k, 40 - 4 * k, 5)), copies=[[0, 0]] * 5) for k in range(4)]
        p.plates[0].items = it
        self.assertTrue(p.arrange(p.plates[0]))
        self.assertEqual(p.problems(p.plates[0]), [])
        it[0].copies = [[0, 0]] * 200
        self.assertFalse(p.arrange(p.plates[0]))

    def test_problems(self):
        p = Project()
        a = Item("A", p.add_mesh(shapes.box(20, 20, 60)), copies=[[50, 50], [60, 50]])
        p.plates[0].items = [a]
        self.assertTrue(any("overlaps" in x for x in p.problems(p.plates[0])))
        a.copies = [[5, 5]]
        self.assertTrue(any("outside" in x for x in p.problems(p.plates[0])))
        a.copies = [[100, 100]]
        p.config["printer"]["eject_height"] = 50.0
        self.assertTrue(any("ejection" in x for x in p.problems(p.plates[0])))

    def test_lay_on_and_auto_orient(self):
        p = Project()
        i = Item("A", p.add_mesh(shapes.box(10, 20, 40)))
        p.lay_on(i, [1, 0, 0])
        self.assertTrue(np.allclose(sorted(p.size(i)[:2]), [20, 40], atol=1e-3))
        self.assertAlmostEqual(p.size(i)[2], 10, places=3)
        t = Item("T", p.add_mesh(shapes.join(shapes.box(6, 6, 20, (12, 12, 0)), shapes.box(30, 30, 4, (0, 0, 20)))))
        p.auto_orient(t)
        n = p.geometry(t)
        low = n[(n[:, :, 2] < 1e-3).all(1)]
        self.assertGreater(np.linalg.norm(np.cross(low[:, 1] - low[:, 0], low[:, 2] - low[:, 0]), axis=1).sum() / 2, 800)


class Series(Base):
    def test_plates_make_a_valid_series(self):
        p = self.project()
        folder = self.dir / "s"
        folder.mkdir()
        for plate in p.plates:
            job.slice_plate(p, plate)
            (folder / f"{plate.name}.gcode").write_text(plate.gcode)
        loaded = series.load_folder(folder)
        self.assertEqual((len(loaded.valid_files), loaded.issues), (2, []))
        for m in loaded.metas.values():
            self.assertIsNotNone(m.time_s)
            self.assertIsNotNone(m.filament_g)
        plan = ExecutionPlan("normal", 2, [PlanItem(f, 2) for f in sorted(loaded.valid_files)])
        text = sequencer.compose(plan, p.transition["gcode"])
        self.assertEqual(text.count("EJECT T=30 H=4"), 4)     # value of each part
        self.assertEqual(text.count("EJECT T=25 H=10"), 4)
        # Filament balance: the header retracts once, every body is neutral.
        e = sum(float(w[1:]) for line in text.splitlines() if line.startswith("G1") for w in line.split() if w[0] == "E")
        used = sum(m.filament_mm for m in loaded.metas.values()) * 4 if hasattr(m, "filament_mm") else None
        if used:
            self.assertAlmostEqual(e / used, 1, delta=0.01)
        self.assertEqual(text.count("; BODYSTART"), 1)

    def test_transition_variable_missing_from_a_file(self):
        f = self.dir / "x.gcode"
        f.write_text("G28\n; BODYSTART\nG1 X1\n; BODYEND\nM84\n")
        with self.assertRaisesRegex(ValueError, "RELEASE_TEMP"):
            sequencer.compose(ExecutionPlan("normal", 1, [PlanItem(f, 1)]), "WAIT {RELEASE_TEMP}")

    def test_start_gcode_variables(self):
        self.assertEqual(job.render("M104 S{nozzle_temperature} {unknown} {x}", {"nozzle_temperature": 210}), "M104 S210 {unknown} {x}")
        p = self.project()
        job.slice_plate(p, p.plates[0])
        head = p.plates[0].gcode.split("; BODYSTART")[0]
        self.assertIn("M109 S215", head)
        self.assertNotIn("{", head)


class Volumes(Base):
    def plate(self, *volumes, part=None, **cfg):
        p = Project()
        p.config["process"].update({"skirt_loops": 0, "elephant_foot": 0.0, **cfg})
        part = part if part is not None else shapes.box(30, 30, 10)
        items = [Item("Part", p.add_mesh(part), copies=[[60, 60], [120, 60]])]
        for kind, tri, x, y, z, over in volumes:
            items.append(Item(kind, p.add_mesh(tri), copies=[[x, y]], kind=kind, z=z, overrides=over))
        p.plates = [Plate("P", items)]
        self.assertEqual(p.problems(p.plates[0]), [])
        return p, job.slice_plate(p, p.plates[0])

    def test_negative_volume_acts_on_the_copy_it_crosses_only(self):
        _, full = self.plate(infill_density=100.0)
        _, cut = self.plate(("negative", shapes.cylinder(5, 30), 60, 60, -5, {}), infill_density=100.0)
        self.assertAlmostEqual(sum(full.volumes.values()) - sum(cut.volumes.values()), np.pi * 25 * 10, delta=60)

    def test_blocker_and_enforcer(self):
        table = shapes.join(shapes.box(6, 30, 12, (12, 0, 0)), shapes.box(30, 30, 3, (0, 0, 12)))
        _, both = self.plate(part=table, support_enable=True, support_type="grid")
        _, less = self.plate(("blocker", shapes.box(80, 80, 30), 60, 60, 0, {}), part=table, support_enable=True, support_type="grid")
        self.assertAlmostEqual(less.volumes["Support"] / both.volumes["Support"], 0.5, delta=0.1)
        _, more = self.plate(("enforcer", shapes.box(80, 80, 30), 60, 60, 0, {}), part=table, support_enable=False, support_type="grid")
        self.assertAlmostEqual(more.volumes["Support"] / both.volumes["Support"], 0.5, delta=0.1)

    def test_infill_zone(self):
        _, a = self.plate(infill_density=10.0)
        _, b = self.plate(("infill", shapes.box(20, 20, 20), 60, 60, 0, {"infill_density": 60.0}), infill_density=10.0)
        self.assertGreater(b.volumes["Sparse infill"], 2 * a.volumes["Sparse infill"])

    def test_volumes_are_saved_and_never_printed_alone(self):
        p, _ = self.plate(("infill", shapes.box(5, 5, 5), 60, 60, 2.5, {}))
        p.save(self.dir / "v.celeau")
        q = Project.load(self.dir / "v.celeau")
        self.assertEqual((q.plates[0].items[1].kind, q.plates[0].items[1].z), ("infill", 2.5))
        self.assertTrue(q.is_current(q.plates[0]))
        q.plates[0].items.pop(0)
        self.assertTrue(q.problems(q.plates[0]))


class Paint(Base):
    TABLE = shapes.join(shapes.box(6, 30, 12, (12, 0, 0)), shapes.box(30, 30, 3, (0, 0, 12)))

    def project_with(self, **item):
        p = Project()
        p.config["process"].update({"skirt_loops": 0, "support_type": "grid"})
        p.plates = [Plate("P", [Item("T", p.add_mesh(self.TABLE), copies=[[60, 60], [120, 60]], **item)])]
        return p, p.plates[0], p.plates[0].items[0]

    def support(self, p):
        return job.slice_plate(p, p.plates[0])

    def test_forces_where_painted_only(self):
        p, _plate, item = self.project_with()
        self.assertNotIn("Support", self.support(p).volumes)
        self.assertTrue(p.touch(item, 3, [-10, 0, 12], 4))
        r = self.support(p)
        s = r.moves[np.isin(r.moves[:, 9], (8, 9))]
        x = np.minimum(abs(s[:, 3] - 50), abs(s[:, 3] - 110))      # same paint on both copies
        self.assertGreater(len(s), 50)
        self.assertLess(x.max(), 4.6)
        self.assertLess(abs(s[:, 4] - 60).max(), 4.6)

    def test_blocks_and_erases(self):
        p, _plate, item = self.project_with()
        p.config["process"]["support_enable"] = True
        full = self.support(p).volumes["Support"]
        for y in range(-15, 16, 3):
            for x in range(-15, -2, 3):
                p.touch(item, 2, [x, y, 12], 4)
        half = self.support(p).volumes["Support"]
        self.assertAlmostEqual(half / full, 0.5, delta=0.08)
        self.assertTrue(p.touch(item, 0, [-10, 0, 12], 100))
        self.assertEqual(item.paint, [])
        self.assertFalse(p.touch(item, 0, [0, 0, 0], 5))

    def test_last_color_wins(self):
        p, _plate, item = self.project_with()
        p.touch(item, 3, [-10, 0, 12], 4)
        self.assertFalse(p.touch(item, 3, [-10, 0.2, 12], 4))      # already covered
        p.touch(item, 2, [-10, 0, 12], 4)
        self.assertEqual([d[0] for d in item.paint], [2])

    def test_paint_follows_the_part(self):
        for change in ({"rotation": [30, 40, 50]}, {"scale": [2, 2, 2]}, {"scale": [-1, 1, 1], "rotation": [0, 0, 20]}):
            p, _plate, item = self.project_with()
            corner = p.geometry(item)[5, 1].astype(float)
            p.touch(item, 3, corner, 2)
            for k, v in change.items():
                setattr(item, k, [float(x) for x in v])
            got = p.painted(item)[0]
            want = p.geometry(item)[5, 1]
            self.assertTrue(np.allclose(got[1:4], want, atol=2e-3), change)
            self.assertAlmostEqual(got[4], 2 * abs(np.linalg.det(item.matrix())) ** (1 / 3), places=3)

    def test_saved_and_checked(self):
        p, plate, item = self.project_with()
        key = p.slice_key(plate)
        p.touch(item, 3, [-10, 0, 12], 4)
        self.assertNotEqual(p.slice_key(plate), key)
        p.save(self.dir / "p.celeau")
        q = Project.load(self.dir / "p.celeau")
        self.assertEqual(q.plates[0].items[0].paint, item.paint)
        self.assertEqual(q.slice_key(q.plates[0]), p.slice_key(plate))
        item.paint = [[9, 0, 0, 0, 1]]
        p.save(self.dir / "bad.celeau")
        with self.assertRaises(ProjectError):
            Project.load(self.dir / "bad.celeau")


class Compatible(Base):
    def test_plates_with_different_temperatures_are_compatible(self):
        p = self.project()
        p.plates[1].overrides.update(nozzle_temperature_first=230)
        metas = []
        for plate in p.plates:
            job.slice_plate(p, plate)
            f = self.dir / f"{plate.name}.gcode"
            f.write_text(plate.gcode)
            metas.append(gcode_meta.analyze(f))
        self.assertEqual([m.hotend_temp for m in metas], [215, 230])
        titles = [w.title for w in gcode_meta.check_compatibility(metas, "")]
        self.assertEqual([t for t in titles if "temp" in t.lower()], [])


class Profiles(Base):
    def test_no_machine_is_preset(self):
        self.assertEqual(profiles.names("printer"), [])
        import settings
        text = " ".join(settings.DEFAULT_TRANSITION.split()) + json.dumps(profiles.BUILTIN)
        for word in ("Celeau", "Ender", "convoyeur", "MANUAL_STEPPER"):
            self.assertNotIn(word, text)
        p = profiles.printer("marlin", "bowden", bed_x=300, bed_y=310, bed_z=400, nozzle_diameter=0.6)
        self.assertEqual((p["bed_y"], p["retraction_length"], "M104 S0" in p["end_gcode"]), (310, 5.0, True))
        profiles.save("printer", "Mine", p)
        self.assertEqual(profiles.get("printer", "Mine")["nozzle_diameter"], 0.6)
        with self.assertRaises(ValueError):
            profiles.printer("klipper", "direct", bed_x=-1, bed_y=1, bed_z=1, nozzle_diameter=1)

    def test_builtins_are_valid(self):
        for scope, group in profiles.BUILTIN.items():
            for name, values in group.items():
                self.assertEqual(profiles.clean(scope, values), values, name)

    def test_user_profiles(self):
        profiles.save("filament", "Mine", {**profiles.get("filament", "Generic PETG"), "flow_ratio": 0.97, "bed_x": 1})
        self.assertEqual(profiles.get("filament", "Mine")["flow_ratio"], 0.97)
        self.assertNotIn("bed_x", profiles.get("filament", "Mine"))
        with self.assertRaises(ValueError):
            profiles.save("filament", "Generic PLA", {})
        profiles.delete("filament", "Mine")
        self.assertNotIn("Mine", profiles.names("filament"))

    def test_schema(self):
        self.assertEqual(len(schema.BY_KEY), len(schema.SETTINGS))
        for s in schema.SETTINGS:
            self.assertEqual(schema.coerce(s.key, s.default), s.default)
        for key, bad in (("layer_height", "nan"), ("wall_count", 2.5), ("infill_pattern", "x"), ("infill_density", 101), ("nope", 1)):
            with self.assertRaises(ValueError):
                schema.coerce(key, bad)


if __name__ == "__main__":
    unittest.main()
