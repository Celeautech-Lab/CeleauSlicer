"""Settings from another slicer. The files below are written by hand from the documented names of the settings."""
import json
import unittest
import zipfile
from unittest import mock

from extra_window import WindowCase, extras, shapes

from slicer import profiles

fs = extras.ALL["foreign_settings"]
ORCA = {
    "layer_height": "0.16", "initial_layer_print_height": "0.2", "outer_wall_line_width": "0.42", "inner_wall_line_width": "105%", "nozzle_diameter": ["0.4"],
    "wall_loops": "4", "wall_sequence": "outer wall/inner wall", "sparse_infill_density": "22%", "sparse_infill_pattern": "crosshatch", "seam_position": "back",
    "enable_support": "1", "support_type": "tree(auto)", "support_threshold_angle": "0", "brim_type": "auto_brim", "brim_width": "5", "outer_wall_speed": ["200"],
    "inner_wall_speed": ["300"], "overhang_3_4_speed": ["50%"], "travel_speed": ["500"], "outer_wall_acceleration": ["5000"], "bridge_acceleration": ["50%"],
    "ironing_type": "no ironing", "fuzzy_skin": "none", "bridge_flow": "0.95", "print_settings_id": "0.16mm Mine",
    "filament_type": ["PETG", "PLA"], "nozzle_temperature": ["250", "220"], "nozzle_temperature_initial_layer": ["255", "220"], "curr_bed_type": "Textured PEI Plate",
    "textured_plate_temp": ["70", "55"], "textured_plate_temp_initial_layer": ["75", "55"], "hot_plate_temp": ["80", "60"], "filament_flow_ratio": ["0.95", "0.98"],
    "enable_pressure_advance": ["0", "0"], "pressure_advance": ["0.03", "0.02"], "filament_settings_id": ["My PETG", "Other"], "fan_min_speed": ["30", "60"]}


class Names(unittest.TestCase):
    def test_every_name_exists_here(self):
        from slicer import schema
        for group, scope in ((fs.PRINT, schema.PROCESS), (fs.MATERIAL, schema.FILAMENT)):
            for key in group:
                self.assertEqual(schema.BY_KEY[key].scope, scope, key)

    def test_orca(self):
        p, m, notes = fs.translate(ORCA)
        want = {"layer_height": 0.16, "first_layer_height": 0.2, "outer_wall_width": 0.42, "inner_wall_width": 0.42, "wall_count": 4, "wall_order": "outer_first",
                "infill_density": 22.0, "infill_pattern": "gyroid", "seam_position": "rear", "support_enable": True, "support_type": "tree", "brim_width": 0.0,
                "outer_wall_speed": 200.0, "overhang_speed": 100.0, "bridge_acceleration": 2500.0, "ironing": False, "fuzzy_skin": False, "bridge_flow": 95.0}
        self.assertEqual({k: p.get(k) for k in want}, want)
        self.assertNotIn("support_threshold", p)
        self.assertEqual((m["filament_type"], m["nozzle_temperature"], m["bed_temperature"], m["bed_temperature_first"], m["flow_ratio"], m["fan_min"]), ("PETG", 250, 70, 75, 0.95, 30))
        self.assertNotIn("pressure_advance", m)
        self.assertEqual(len(notes), 2)

    def test_prusa(self):
        p, m, _notes = fs.translate({"layer_height": "0.2", "perimeters": "3", "external_perimeter_speed": "50%", "perimeter_speed": "80", "fill_density": "15%", "fill_pattern": "gyroid",
                                     "external_perimeters_first": "0", "support_material": "1", "support_material_style": "organic", "temperature": "215,215", "first_layer_temperature": "220,215",
                                     "bed_temperature": "60,60", "extrusion_multiplier": "0.98,1", "filament_type": "PLA;PLA", "solid_infill_extrusion_width": "0"})
        self.assertEqual((p["wall_count"], p["outer_wall_speed"], p["infill_density"], p["support_type"], p["wall_order"], p["solid_infill_width"]), (3, 40.0, 15.0, "tree", "inner_first", 0.0))
        self.assertEqual((m["nozzle_temperature"], m["nozzle_temperature_first"], m["bed_temperature"], m["flow_ratio"], m["filament_type"]), (215, 220, 60, 0.98, "PLA"))


class Page(WindowCase):
    def offer(self, path, key="make"):
        from ui.dialogs import Dialog
        with mock.patch.object(Dialog, "exec", lambda d: setattr(d, "result_key", key)):
            self.w.offer_settings(path)

    def test_project(self):
        with zipfile.ZipFile(self.dir / "a.3mf", "w") as z:
            z.writestr("Metadata/project_settings.config", json.dumps(ORCA))
        self.offer(self.dir / "a.3mf")
        ws = self.w.ws
        self.assertEqual((ws.project.presets["process"], ws.project.presets["filament"]), ("0.16mm Mine", "My PETG"))
        self.assertEqual((ws.project.config["process"]["wall_count"], ws.project.config["filament"]["bed_temperature"]), (4, 70))
        self.assertIn("0.16mm Mine", profiles.names("process"))

    def test_file_made_here(self):
        ws = self.w.ws
        for key, value in (("wall_count", 6), ("infill_density", 33.0), ("overhang_gradual", True)):
            ws.set_value("series", key, value)
        self.add(shapes.box(15, 15, 3))
        self.slice()
        (self.dir / "mine.gcode").write_text(ws.plate.gcode)
        for key in ("wall_count", "infill_density", "overhang_gradual"):
            ws.reset_value("series", key)
        self.offer(self.dir / "mine.gcode")
        c = ws.project.config["process"]
        self.assertEqual((c["wall_count"], c["infill_density"], c["overhang_gradual"], ws.project.presets["process"]), (6, 33.0, True, "mine"))

    def test_nothing_in_it(self):
        (self.dir / "x.gcode").write_text("G28\n")
        self.offer(self.dir / "x.gcode")
        self.assertEqual(self.w.ws.project.presets["process"], "0.20 mm Standard")


if __name__ == "__main__":
    unittest.main()
