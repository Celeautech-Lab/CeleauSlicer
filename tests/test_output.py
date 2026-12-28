"""What is written for the printers: arcs, even flow, other firmwares, binary files, replacements and scripts."""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
from extra_window import WindowCase, extras, shapes
from test_engine import run

import bgcode
import gcode_meta
from slicer import engine, job, machine_file, profiles, schema
from slicer.project import Item, Project


def plate(printer=None, process=None, tri=None, firmware="marlin"):
    p = Project({"printer": {**profiles.printer(firmware, "direct", bed_x=220, bed_y=220, bed_z=250, nozzle_diameter=0.4), **(printer or {})}, "process": process or {}})
    p.plates[0].items.append(Item("part", p.add_mesh(shapes.cylinder(12, 3, 120) if tri is None else tri), copies=[[110.0, 110.0]]))
    return p, p.plates[0], job.slice_plate(p, p.plates[0])


def turns(text):
    return len(re.findall(r"(?m)^G[23] ", text))


def flows(r):
    m = r.moves
    printed = m[:, 9] < engine.TRAVEL
    w, h = m[:, 6], m[:, 7]
    return np.where(printed, m[:, 8] * ((w - h) * h + np.pi / 4 * h * h), 0), printed


class Arcs(unittest.TestCase):
    def test_same_path_in_fewer_lines(self):
        plain, arcs = (plate({"arc_fitting": on}) for on in (False, True))
        a, b = plain[1].gcode, arcs[1].gcode
        self.assertEqual(turns(a), 0)
        self.assertGreater(turns(b), 100)
        self.assertLess(len(b), 0.6 * len(a))
        # Read back, both draw the same lines with the same filament.
        for name, reader in (("length", lambda m: np.hypot(m[:, 3] - m[:, 0], m[:, 4] - m[:, 1]).sum()), ("time", lambda m: m[:, 11].sum())):
            u, v = (reader(m[m[:, 9] < engine.TRAVEL]) for m in (engine.view(a)[0], engine.view(b)[0]))
            self.assertAlmostEqual(u / v, 1, 2, name)
        e = [sum(float(x) for x in re.findall(r"(?m)^G[123] X.* E(\S+)", t.split("; BODYSTART")[1])) for t in (a, b)]
        self.assertAlmostEqual(e[0], e[1], 1)

        def points(text):
            m = engine.view(text)[0]
            m = m[(m[:, 9] == 0) & (np.abs(m[:, 5] - 1.0) < 1e-3)]
            return m[:, 3:5]
        radius = np.hypot(*(points(b) - 110).T)
        self.assertLess(np.ptp(radius), 0.03)
        self.assertAlmostEqual(radius.mean(), np.hypot(*(points(a) - 110).T).mean(), 2)

    def test_not_on_straight_parts_nor_vases(self):
        self.assertEqual(turns(plate({"arc_fitting": True}, {"skirt_loops": 0, "infill_pattern": "grid"}, tri=shapes.box(20, 20, 3))[1].gcode), 0)
        vase = plate({"arc_fitting": True}, {"spiral_vase": True, "bottom_layers": 0, "skirt_loops": 0})[2]
        self.assertEqual(turns(vase.body.split(";LAYER_CHANGE", 3)[-1]), 0)

    def test_reach_of_an_arc(self):
        xs, ys = gcode_meta.arc_reach((10, 0), (-10, 0), -10, 0, True)
        self.assertEqual(([round(v, 6) for v in xs], [round(v, 6) for v in ys]), ([10.0], [10.0]) if xs else ([], [10.0]))
        self.assertAlmostEqual(min(gcode_meta.arc_reach((10, 0), (-10, 0), -10, 0, False)[1]), -10)
        xs, ys = gcode_meta.arc_reach((10, 0), (10, 0), -10, 0, True)               # a whole turn
        self.assertEqual((round(max(ys), 6), round(min(ys), 6), round(min(xs), 6)), (10, -10, -10))
        view = engine.view(";TYPE:Outer wall\nG90\nM83\nG1 X10 Y0 Z0.2 F600\nG3 X-10 Y0 R10 E1\nG2 X10 Y0 I10 J0 E1\n")[0]
        self.assertAlmostEqual(view[:, 4].max(), 10, 1)
        self.assertAlmostEqual(np.hypot(view[:, 3] - view[:, 0], view[:, 4] - view[:, 1]).sum(), 2 * np.pi * 10, 0)


class EvenFlow(unittest.TestCase):
    def test_no_step(self):
        tri = shapes.join(shapes.box(40, 40, 2), shapes.box(60, 40, 1, (0, 0, 2)))                    # the walls go over the edge without a stop
        kw = {"inner_wall_speed": 120.0, "outer_wall_speed": 120.0, "overhang_speed": 15.0, "default_acceleration": 5000.0, "outer_wall_acceleration": 5000.0, "max_volumetric_speed": 0.0, "infill_density": 0.0, "slow_layer_time": 0.0}
        plain, even = run(tri, **kw), run(tri, **kw, flow_change=40.0)

        def steps(r):
            q, printed = flows(r)
            m = r.moves
            short = printed | (m[:, 9] == engine.TRAVEL) & (np.linalg.norm(m[:, 3:6] - m[:, 0:3], axis=1) < 1.0) & (m[:, 5] == m[:, 2])
            run_ = np.cumsum(~short)[printed]                     # lines drawn in a row, tiny travels between them
            return np.abs(np.diff(q[printed]))[run_[1:] == run_[:-1]].max()
        self.assertGreater(steps(plain), 5)
        self.assertLess(steps(even), 2.0)
        self.assertAlmostEqual(even.filament_mm, plain.filament_mm, 1)
        self.assertGreater(even.time_s, plain.time_s)
        self.assertLess(even.time_s, 1.5 * plain.time_s)
        self.assertEqual(len(even.layers), len(plain.layers))
        self.assertAlmostEqual(np.hypot(even.moves[:, 3] - even.moves[:, 0], even.moves[:, 4] - even.moves[:, 1]).sum() / np.hypot(plain.moves[:, 3] - plain.moves[:, 0], plain.moves[:, 4] - plain.moves[:, 1]).sum(), 1, 4)
        for z, h, _t, a, b in even.layers:                                        # every move is still in its layer
            m = even.moves[int(a):int(b)]
            self.assertLess(np.abs(m[m[:, 9] < engine.TRAVEL, 5] - z).max(), 1e-3)


class Firmwares(unittest.TestCase):
    def test_commands(self):
        material = {"pressure_advance": 0.05}
        for firmware, has, never in (("klipper", ("SET_VELOCITY_LIMIT", "SET_PRESSURE_ADVANCE"), ("M204", "M900", "M572", "M486")), ("marlin", ("M204 S", "M900 K0.05"), ("SET_", "M572", "EXCLUDE")),
                                     ("reprap", ("M204 P", "M572 D0 S0.05"), ("SET_", "M900")), ("smoothie", ("M204 S",), ("M900", "SET_", "M572")), ("repetier", ("M201 X", "M202 X"), ("M204", "M900", "SET_"))):
            p, q, _r = plate(firmware=firmware)
            p.config["filament"].update(material)
            job.slice_plate(p, q)
            body = q.gcode.split("; BODYSTART")[1].split("; BODYEND")[0]
            for t in has:
                self.assertTrue(t in body, (firmware, t))
            for t in never:
                self.assertFalse(t in body, (firmware, t))
        self.assertEqual([schema.pause({"gcode_flavor": f, "pause_gcode": ""}) for f in ("klipper", "marlin", "reprap", "smoothie", "repetier")], ["PAUSE", "M0", "M226", "M600", "M0"])

    def test_labels(self):
        p, q, _r = plate({"object_labels": True})
        q.items[0].copies = [[80.0, 80.0], [140.0, 80.0]]
        job.slice_plate(p, q)
        marks = re.findall(r"(?m)^M486 (\S+)", q.gcode)
        self.assertEqual((marks[0], marks[-1], set(marks[1:])), ("T2", "S-1", {"S0", "S1", "S-1"}))
        self.assertFalse("M486" in plate({"object_labels": True}, firmware="klipper")[1].gcode)

    def test_read_in_a_file(self):
        base = {"printable_area": ["0x0", "200x0", "200x200", "0x200"], "printable_height": "200", "nozzle_diameter": ["0.4"], "machine_start_gcode": "G28"}
        for theirs, ours in (("reprapfirmware", "reprap"), ("smoothie", "smoothie"), ("marlin2", "marlin"), ("klipper", "klipper")):
            with mock.patch.object(machine_file, "settings_of", lambda _p, theirs=theirs: {**base, "gcode_flavor": theirs}):
                self.assertEqual(machine_file.read("x.3mf").values["gcode_flavor"], ours)


class Binary(unittest.TestCase):
    def test_back_and_forth(self):
        _p, q, _r = plate()
        raw = bgcode.pack(q.gcode)
        self.assertLess(len(raw), len(q.gcode) / 3)
        text = bgcode.unpack(raw)
        moves = [engine.view(t)[0] for t in (q.gcode, text)]
        np.testing.assert_allclose(moves[0], moves[1], atol=1e-4)
        self.assertEqual([m for m in re.findall(r"(?m)^M\d.*$", q.gcode)], [m for m in re.findall(r"(?m)^M\d.*$", text)])
        for keep in ("; BODYSTART", "; BODYEND", "; settings", "; layer_height = 0.2"):
            self.assertTrue(keep in text, keep)

    def test_any_bytes(self):
        rng = np.random.default_rng(3)
        for data in (b"", b"a", b"abc" * 5000, bytes(rng.integers(0, 256, 5000, np.uint8)), bytes(rng.integers(65, 68, 20000, np.uint8)), b"\0" * 9000):
            for what in (1, 2):
                self.assertEqual(bgcode._pack(bgcode._pack(data, what), -what, len(data)), data)

    def test_damaged(self):
        raw = bgcode.pack(plate()[1].gcode)
        for bad in (b"GCDE", b"nothing", raw[:100], raw[:-50], raw[:4] + b"\x09" + raw[5:]):
            self.assertRaises(bgcode.BinaryError, bgcode.unpack, bad)

    @unittest.skipIf(subprocess.run(["which", "bgcode"], capture_output=True).returncode, "the tool of Prusa is not installed")
    def test_with_the_tool_of_prusa(self):
        """Its own files are read here, and ours by it."""
        _p, q, _r = plate()
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "a.bgcode").write_bytes(bgcode.pack(q.gcode))
            subprocess.run(["bgcode", "a.bgcode"], cwd=tmp, check=True, capture_output=True)
            np.testing.assert_allclose(engine.view((Path(tmp) / "a.gcode").read_text())[0], engine.view(q.gcode)[0], atol=1e-4)
            body = q.gcode.split("; BODYSTART")[1].split("; BODYEND")[0]
            theirs = f"; generated by PrusaSlicer 2.7.0+x64 on 2023-11-23 at 10:00:00 UTC\n\n{body}\n; filament used [mm] = 12.3\n; estimated printing time (normal mode) = 5m 3s\n\n" \
                     "; prusaslicer_config = begin\n; printer_model = MK4\n; nozzle_diameter = 0.4\n; bed_shape = 0x0,250x0,250x210,0x210\n; max_print_height = 220\n; start_gcode = G28\n; gcode_flavor = marlin2\n; prusaslicer_config = end\n\n"
            for encoding in "012":
                for compression in "0123":
                    (Path(tmp) / "b.gcode").write_text(theirs)
                    subprocess.run(["bgcode", "b.gcode", f"--gcode_encoding={encoding}", f"--gcode_compression={compression}", "--slicer_metadata_compression=1"], cwd=tmp, check=True, capture_output=True)
                    text = bgcode.read(Path(tmp) / "b.bgcode")
                    np.testing.assert_allclose(engine.view(text)[0][:, 3:6], engine.view(body)[0][:, 3:6], atol=1e-4)
                    m = machine_file.read(Path(tmp) / "b.bgcode")
                    self.assertEqual((m.values["bed_y"], m.values["nozzle_diameter"], m.values["start_gcode"]), (210, 0.4, "G28"))


class Steps(unittest.TestCase):
    steps = extras.ALL["gcode_steps"]

    def test_replacements(self):
        p, q, _r = plate({"gcode_replace": "M107 --> M107 ; off\n/^M106 S(\\d+)$/ --> M106 P1 S\\1\n; settings --> ; settings\\n; more = 1"})
        self.assertIsNotNone(re.search(r"(?m)^M106 P1 S\d+$", q.gcode))
        self.assertIsNone(re.search(r"(?m)^M106 S", q.gcode))
        self.assertTrue("M107 ; off" in q.gcode and "; settings\n; more = 1\n" in q.gcode)
        for bad, said in (("nothing", "no “-->”"), ("/(/ --> a", "Replacement 1"), ("/a/ --> \\3", "Replacement 1"), ("; BODYEND --> x", "marks")):
            p.config["printer"]["gcode_replace"] = bad
            with self.assertRaisesRegex(engine.EngineError, said):
                job.slice_plate(p, q)


class Window(WindowCase):
    KEEP = {"gcode_steps": {"on": True, "scripts": []}}

    def test_scripts_and_binary(self):
        script = self.dir / "add.py"
        script.write_text("import sys\nopen(sys.argv[-1], 'a').write('; added\\n')\n")
        bad = self.dir / "bad.py"
        bad.write_text("import sys\nsys.exit('no way')\n")
        self.w.script_box.setPlainText(f'"{sys.executable}" "{script}"')
        self.add(shapes.box(20, 20, 4))
        self.slice()
        for name in ("a.gcode", "b.bgcode"):
            with mock.patch("ui.main_window.QFileDialog.getSaveFileName", return_value=(str(self.dir / name), "")) as asked:
                self.w.export_plate()
            self.assertIn("*.bgcode", asked.call_args[0][3])
            self.assertTrue(bgcode.read(self.dir / name).rstrip().endswith("; added"))
        self.assertEqual((self.dir / "b.bgcode").read_bytes()[:4], bgcode.MAGIC)
        self.assertFalse("add.py" in self.w.ws.plate.gcode)
        self.w.script_box.setPlainText(f'"{sys.executable}" "{bad}"')
        with mock.patch("ui.main_window.QFileDialog.getSaveFileName", return_value=(str(self.dir / "c.gcode"), "")), mock.patch("ui.main_window.dialogs.error") as error:
            self.w.export_plate()
        self.assertIn("no way", error.call_args[0][2])

    def test_series_in_binary(self):
        self.add(shapes.box(20, 20, 4))
        self.w.ws.project.plates[0].count = 2
        out = self.series("s.bgcode")
        text = bgcode.read(out)
        self.assertEqual(text.count("\n;Z:0.2\n"), 2)
        import jobs
        self.assertIsNotNone(jobs.find("s.bgcode", out.stat().st_size))


if __name__ == "__main__":
    unittest.main()
