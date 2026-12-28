"""Printer read in a file of another slicer, its macros, the zones of the bed and the progress of a series."""
import json
import math
import re
import unittest
import zipfile

import jobs
import planning
import sequencer
import shapes
from plan import ExecutionPlan, PlanItem
from printers import State
from slicer import job, machine_file, macros, profiles, project, schema
from slicer.engine import EngineError
from slicer.project import Item, Project
from test_project import Base

# Written for this test; same kind of content as the files of these slicers, no line taken from them.
START = r'''G28 ; home
M190 S[bed_temperature_initial_layer_single]
{if curr_bed_type=="Textured PEI Plate"}
G29.1 Z{-0.04}
{elsif nothing_here > 1}
BAD
{endif}
M109 S{nozzle_temperature_initial_layer[initial_extruder]-20}
G29 A X{first_layer_print_min[0]} Y{first_layer_print_min[1]} I{first_layer_print_size[0]} J{first_layer_print_size[1]}
M106 P3 S{special_fan[initial_extruder] * 255 / 100}'''
CHANGE = r'''M620 S[next_extruder]A
{if flush_length > 1}G1 E{flush_length_1} F{new_filament_e_feedrate}
{endif}M109 S[nozzle_temperature_range_high]
T[next_extruder]
G1 X{x_after_toolchange} Y{y_after_toolchange} F30000
M621 S[next_extruder]A'''
CONFIG = {"printable_area": "0x0,256x0,256x256,0x256", "printable_height": "250", "nozzle_diameter": "0.4", "gcode_flavor": "marlin",
          "printer_model": "Bambu Lab P1S", "curr_bed_type": "Textured PEI Plate", "bed_exclude_area": "0x0,18x0,18x28,0x28", "retraction_length": "0.8,0.8",
          "z_hop": "0.4", "special_fan": "50,60", "unused_thing": "1", "machine_load_filament_time": "29", "machine_unload_filament_time": "28",
          "machine_start_gcode": START, "machine_pause_gcode": "M400 U1", "machine_end_gcode": "M104 S0 ; {max_layer_z + 5}\nG1 Z{min(max_layer_z + 5, printable_height)}",
          "layer_change_gcode": "; layer\nM991 S0 P{layer_num}", "change_filament_gcode": CHANGE}


class Machine(Base):
    def gcode(self, name="p.gcode", **more):
        path = self.dir / name
        rows = "\n".join(f"; {k} = " + str(v).replace("\n", "\\n") for k, v in {**CONFIG, **more}.items())
        path.write_text(f"; HEADER_BLOCK_START\n; HEADER_BLOCK_END\n; CONFIG_BLOCK_START\n{rows}\n; CONFIG_BLOCK_END\nG28\n", encoding="utf-8")
        return path

    def test_read(self):
        m = machine_file.read(self.gcode())
        v = m.values
        self.assertEqual((v["bed_x"], v["bed_y"], v["bed_z"], v["nozzle_diameter"], v["retraction_length"], v["z_hop"], v["change_time"]), (256, 256, 250, 0.4, 0.8, 0.4, 57))
        self.assertEqual((v["gcode_language"], v["filament_system"], v["progress_report"], v["printer_model"]), ("macro", "machine", "layers", "Bambu Lab P1S"))
        self.assertEqual((v["start_gcode"], v["change_gcode"]), (START, CHANGE))
        self.assertEqual(json.loads(v["macro_values"]), {"special_fan": [50, 60]})
        self.assertEqual(m.missing, ["nothing_here"])
        self.assertEqual([schema.pause(c) for c in (v, profiles.printer("marlin", "direct"), profiles.printer("klipper", "direct"))], ["M400 U1", "M0", "PAUSE"])
        self.assertEqual(profiles.clean("printer", v), v)

    def test_read_a_project_and_a_package(self):
        with zipfile.ZipFile(self.dir / "p.3mf", "w") as z:
            z.writestr("Metadata/project_settings.config", json.dumps({**CONFIG, "printable_area": ["0x0", "256x0", "256x256", "0x256"], "nozzle_diameter": ["0.4"]}))
        with zipfile.ZipFile(self.dir / "p.gcode.3mf", "w") as z:
            z.write(self.gcode(), "Metadata/plate_2.gcode")
            z.writestr("Metadata/slice_info.config", '<config><plate><metadata key="printer_model_id" value="C12"/></plate></config>')
        a, b = (machine_file.read(self.dir / n).values for n in ("p.3mf", "p.gcode.3mf"))
        self.assertEqual(b.pop("printer_model_id"), "C12")
        self.assertEqual(a, b)

    def test_prusa(self):
        path = self.dir / "x.gcode"
        path.write_text("G28\n; bed_shape = 0x0,250x0,250x210,0x210\n; max_print_height = 220\n; nozzle_diameter = 0.4\n; gcode_flavor = marlin2\n; printer_model = MK4\n"
                        "; start_gcode = M862.3 P \"[printer_model]\"\\nM104 S{first_layer_temperature[0]}\n; end_gcode = M84\n; toolchange_gcode = \n; retract_length = 0.7\n; retract_restart_extra = 0.15\n")
        v = machine_file.read(path).values
        self.assertEqual(v["restart_extra"], 0.15)
        self.assertEqual((v["bed_y"], v["retraction_length"], v["progress_report"], v["filament_system"] if "filament_system" in v else ""), (210, 0.7, "percent", ""))
        self.assertEqual(v["start_gcode"], 'M862.3 P "[printer_model]"\nM104 S{first_layer_temperature[0]}')

    def test_refused(self):
        star = ",".join(f"{100 + r * math.cos(k * math.pi / 6):.2f}x{100 + r * math.sin(k * math.pi / 6):.2f}" for k, r in enumerate((100, 60) * 6))
        origin = [] if "bed_left" in schema.BY_KEY else [({"printable_area": "-100x-100,100x-100,100x100,-100x100"}, "origin")]
        for more, text in (*origin, ({"printable_area": star}, "bed"), ({"nozzle_diameter": ""}, "size of the bed")):
            with self.assertRaisesRegex(machine_file.MachineError, text):
                machine_file.read(self.gcode(**more))
        (self.dir / "bad.3mf").write_bytes(b"no")
        (self.dir / "other.gcode").write_text("G28\n")
        for name in ("bad.3mf", "other.gcode"):
            with self.assertRaises(machine_file.MachineError):
                machine_file.read(self.dir / name)

    def machine(self, **more):
        p = Project({"printer": {**profiles.printer("marlin", "direct"), **machine_file.read(self.gcode(**more)).values},
                     "filament": profiles.get("filament", "Generic PLA"), "process": {"skirt_loops": 0}})
        tri = shapes.box(20, 20, 2)
        p.plates[0].items.append(Item("a", p.add_mesh(tri), copies=[[128, 128]]))
        return p

    def test_slice(self):
        p = self.machine()
        job.slice_plate(p, p.plates[0])
        g = p.plates[0].gcode
        head, _s, rest = g.partition("; BODYSTART\n")
        body, _s, foot = rest.partition("; BODYEND\n")
        c = p.config["filament"]
        self.assertIn(f"M190 S{c['bed_temperature_first']}\nG29.1 Z-0.04\nM109 S{c['nozzle_temperature_first'] - 20}\n", head)
        self.assertRegex(head, r"G29 A X118\.\d+ Y118\.\d+ I19\.\d+ J19\.\d+\nM106 P3 S127\n")
        self.assertIn("; printer_model = Bambu Lab P1S\n", head)
        self.assertEqual(re.findall(r"M991 S0 P(\d+)", body), [str(k) for k in range(10)])
        self.assertEqual(re.findall(r"M73 L(\d+)", body), [str(k + 1) for k in range(10)])
        self.assertTrue(body.count("M73 P") == 10 and "M73 P0 R" in body)
        self.assertIn("G1 Z7", foot)
        self.assertNotRegex(g, r";@|\{(?!\")")

    def test_change(self):
        p = self.machine()
        p.extra = [{"preset": "Generic PETG", "config": profiles.get("filament", "Generic PETG"), "color": "#FF0000"}]
        p.plates[0].items[0].bands = [[1, 2, 1]]
        r = job.slice_plate(p, p.plates[0])
        body = p.plates[0].gcode.partition("; BODYSTART\n")[2]
        self.assertEqual((r.changes, body.count("M620 S1A"), body.count("M621 S1A")), (1, 1, 1))
        petg = p.extra[0]["config"]
        self.assertIn(f"M109 S{p.config['filament']['nozzle_temperature'] + 20}\nT1\n", body)
        self.assertGreater(float(re.search(r"G1 E([\d.]+) F(\d+)\nM109", body)[1]), 10)
        x, y = map(float, re.search(r"T1\nG1 X([\d.]+) Y([\d.]+) F30000", body).groups())
        self.assertTrue(10 < x < 250 and 10 < y < 250)
        self.assertEqual(petg["filament_type"], "PETG")

    def test_missing_value_stops(self):
        p = self.machine(machine_start_gcode="G28 {mystery + 1}")
        with self.assertRaisesRegex(EngineError, "mystery"):
            job.slice_plate(p, p.plates[0])
        p.config["printer"]["macro_values"] = '{"mystery": 4}'
        job.slice_plate(p, p.plates[0])
        self.assertIn("G28 5\n", p.plates[0].gcode)

    def test_closed_zone(self):
        p = self.machine()
        i = p.plates[0].items[0]
        i.copies = [[15, 15]]
        self.assertIn("a: in the zone where nothing is printed", p.problems(p.plates[0]))
        p.config["printer"].update(bed_x=80.0, bed_y=80.0)
        i.copies = [[0, 0]] * 8
        i.copies = [list(c) for c in i.copies]
        self.assertTrue(p.arrange(p.plates[0]))
        self.assertEqual(p.problems(p.plates[0]), [])
        self.assertEqual(project.zones({"bed_exclude": "0x0,18x0,18x28,0x28,40x40,50x40,50x50,40x50"}), [(0, 0, 18, 28), (40, 40, 50, 50)])
        self.assertEqual(project.zones({"bed_exclude": ""}), [])


class Macros(unittest.TestCase):
    def test_language(self):
        v = {"a": [1, 2], "b": 2.5, "s": "PETG", "current_extruder": 1, "yes": True}
        for text, out in (("{a[0]+1} [a] [a_0] {b*2}", "2 2 1 5"), ("{7/2} {7/2.0} {-b}", "3 3.5 -2.5"), ('{if s=="PLA"}x{elsif s =~ /P.*G/}y{else}z{endif}', "y"),
                          ("{yes ? 1 : nope}{if not yes and nope}{endif}", "1"), ("{local t = 3; t * t}", "9"), ("[not this] {digits(5, 3)}", "[not this]   5"),
                          ('{"a}b"}', "a}b"), ("{if a[1] > 1 || nope}{if false}1{else}2{endif}{endif}", "2"), ("{min(3, b, 7)}{max(1,2)}", "2.52")):
            self.assertEqual(macros.evaluate(text, v), out, text)
        for bad in ("{nope}", "{if 1}", "{1 +}", "{endif}", "{a", "{1/0}", "{@}", "{s * 2}"):
            with self.assertRaises(macros.MacroError, msg=bad):
                macros.evaluate(bad, v)


class SeriesProgress(Base):
    def test_whole_file(self):
        items = []
        for n, minutes in (("a", 10), ("b", 30)):
            path = self.dir / f"{n}.gcode"
            path.write_text(f"; HEAD\n; BODYSTART\nM73 P0 R{minutes}\nM73 L1\nG1 X1\nM73 P50 R{minutes // 2} ; half\nM73 L2\n; BODYEND\nM84\n")
            items.append(PlanItem(path, 1))
        plan = ExecutionPlan("normal", 2, items)
        lines = list(sequencer.iter_lines(plan, "PAUSE", sequencer.ComposeOptions(part_times=[600.0, 1800.0] * 2)))
        self.assertEqual([t for t in lines if t.startswith("M73 P")], ["M73 P0 R80", "M73 P6 R75 ; half", "M73 P12 R70", "M73 P31 R55 ; half", "M73 P50 R40",
                                                                       "M73 P56 R35 ; half", "M73 P62 R30", "M73 P81 R15 ; half"])
        self.assertEqual([t for t in lines if t.startswith("M73 L")], [f"M73 L{k}" for k in range(1, 9)])
        plain = list(sequencer.iter_lines(plan, "PAUSE"))
        self.assertEqual(plain.count("M73 P0 R10"), 2)          # nothing changes without the times
        self.assertEqual(sequencer.counted_layers(items[0].path), 2)

    def test_part_from_the_printer(self):
        j = jobs.Job("Série n°1.gcode", 1000, "s", 4, [1, 2, 3, 4], [250, 500, 750, 1000], "", [600, 2400, 3000, 4800], [2, 4, 6, 8])
        jobs.add([j])
        self.assertIsNotNone(jobs.find("S_rie_n_1.gcode.3mf"))
        self.assertIsNotNone(jobs.find("S_rie_n_1"))
        self.assertIsNone(jobs.find("Série n°1.gcode", 999))
        for state, expected in ((State(position=500, size=1000), (2, True)), (State(layer=5, layers=8), (2, True)), (State(progress=0.55), (2, False)),
                                (State(progress=0.1, remaining=2400 - 60), (2, False)), (State(), (0, False)), (State(progress=1.0), (3, False))):
            self.assertEqual(j.reached(state), expected, state)

    def test_times_of_a_schedule(self):
        slots = [planning.Slot(1, self.dir, 1, 60, 1, 1, 0, 60), planning.Slot(2, self.dir, 1, 60, 1, 1, 90, 150), planning.Slot(3, self.dir, 1, 60, 1, 2, 200, 260)]
        sched = type("S", (), {"slots": slots})()
        self.assertEqual(planning.part_times(sched), {1: 90, 2: 60, 3: 60})


if __name__ == "__main__":
    unittest.main()
