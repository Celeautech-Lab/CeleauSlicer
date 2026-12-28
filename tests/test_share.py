"""Profiles in a file: what goes in, what never does, what is accepted from someone else."""
import copy
import json
import os
import random
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
import extras  # noqa: E402
import lab  # noqa: E402
import settings  # noqa: E402
import share  # noqa: E402
from slicer import profiles, schema, specimens  # noqa: E402
from slicer.project import Project  # noqa: E402

SECRETS = ("192.0.2.77", "S3cretKey", "Us3rN4me")


class Share(unittest.TestCase):
    def setUp(self):
        self._dirs = [tempfile.TemporaryDirectory() for _ in range(3)]
        self.a, self.b, self.files = (Path(d.name) for d in self._dirs)
        self._env = mock.patch.dict(os.environ)
        self._env.start()
        self.computer(self.a)

    def tearDown(self):
        self._env.stop()
        for d in self._dirs:
            d.cleanup()

    def computer(self, folder):
        for k in ("XDG_CONFIG_HOME", "APPDATA", "HOME"):
            os.environ[k] = str(folder)

    def fill(self):
        profiles.save("printer", "Atelier", profiles.printer("klipper", "direct", bed_x=220, bed_y=210, bed_z=250, nozzle_diameter=0.4))
        profiles.save("printer", "Petite", profiles.printer("marlin", "bowden", bed_x=120, bed_y=120, bed_z=120, nozzle_diameter=0.4))
        profiles.save("filament", "PETG noir", {**profiles.get("filament", "Generic PETG"), "nozzle_temperature": 242})
        profiles.save("process", "0.16 mm fin", {**profiles.get("process", "0.20 mm Standard"), "layer_height": 0.16})
        profiles.save("object", "Crochets", {"wall_count": 6, "infill_density": 45.0})
        settings.save_transition("G91\nG1 Z10\nPAUSE")
        settings.save_options(electricity_price=0.21, simple_mode=True)
        extras.save("_switches", {"photo": False})
        settings.save_printers([{"id": "1", "kind": "moonraker", "name": "Atelier", "host": SECRETS[0], "key": SECRETS[1], "user": SECRETS[2],
                                 "serial": SECRETS[2], "options": {}, "pins": {}}], "1")
        _plates, bars = specimens.build(Project(), ["tension_XY", "infill"], 3, "small")
        mid = lab.add_bars("PLA essai", lab.conditions({"filament_type": "PLA", "layer_height": 0.2, "wall_count": 3}), bars)
        lab.set_bar(lab.bars(mid)[0]["id"], force=1012.0)
        lab.add_print("secret-client.gcode", 1, "Client", 1, [1], [])

    def test_everything_goes_to_another_computer(self):
        self.fill()
        path = share.write(self.files / "tout", share.everything())
        self.assertEqual(path.name, "tout.celeauprofile")
        self.computer(self.b)
        entries = share.read(path)
        self.assertEqual({share.state(e) for e in entries if e.kind in share.PROFILES}, {"new"})
        share.install(entries)
        for kind, name in (("printer", "Atelier"), ("printer", "Petite"), ("filament", "PETG noir"), ("process", "0.16 mm fin"), ("object", "Crochets")):
            here = profiles.get(kind, name)
            self.computer(self.a)
            self.assertEqual(here, profiles.get(kind, name))
            self.computer(self.b)
        self.assertEqual(settings.load_options()["electricity_price"], 0.21)
        self.assertTrue(settings.load_options()["simple_mode"])
        self.assertIs(extras.load("_switches")["photo"], False)
        mid = next(m["id"] for m in lab.materials() if m["name"] == "PLA essai")
        self.assertEqual((len(lab.bars(mid)), lab.bars(mid)[0]["force"], lab.materials()[0]["conditions"]["wall_count"]), (18, 1012.0, 3))
        self.assertEqual({e.name for e in entries if share.state(e) != "same"}, set())
        self.assertEqual(share.install(entries), [])                                # twice changes nothing

    def test_nothing_private_goes_out(self):
        self.fill()
        text = share.write(self.files / "tout", share.everything()).read_text(encoding="utf-8")
        for word in (*SECRETS, "client", str(self.a)):
            self.assertNotIn(word.lower(), text.lower())

    def test_one_item_alone(self):
        self.fill()
        for kind, name in (("printer", "Petite"), ("filament", "PETG noir"), ("process", "0.16 mm fin"), ("object", "Crochets"), ("transition", None), ("material", "PLA essai")):
            self.computer(self.a)
            entry = next(e for e in share.mine(kind) if name in (None, e.name))
            path = share.write(self.files / kind, [entry])
            with tempfile.TemporaryDirectory() as tmp:
                self.computer(tmp)
                self.assertEqual([(e.kind, e.name) for e in share.read(path)], [(kind, entry.name)])
                done = share.install(share.read(path))
                self.assertEqual(done, [(kind, entry.name)])
                self.assertIn(entry.name, [e.name for e in share.mine(kind)])

    def test_unsaved_changes_go_out_with_a_single_profile(self):
        values = {**profiles.get("filament", "Generic PLA"), "nozzle_temperature": 199}
        e = share.read(share.write(self.files / "pla", [share.profile("filament", "Generic PLA", values)]))[0]
        self.assertEqual(share.state(e), "other")
        self.assertEqual(share.install([e], replace=True), [("filament", "Generic PLA (2)")])      # a built-in profile stays
        self.assertEqual(profiles.get("filament", "Generic PLA (2)")["nozzle_temperature"], 199)

    def test_same_name_with_other_values(self):
        self.fill()
        entries = [e for e in share.read(share.write(self.files / "a", share.everything())) if e.kind != share.OPTIONS]
        profiles.save("object", "Crochets", {"wall_count": 2})
        lab.set_bar(lab.bars(lab.materials()[0]["id"])[0]["id"], force=5.0)
        settings.save_transition("PAUSE")
        self.assertEqual({(e.kind, e.name) for e in entries if share.state(e) == "other"},
                         {("object", "Crochets"), ("material", "PLA essai"), ("transition", settings.load_presets()[1])})
        done = share.install(entries)
        self.assertIn(("object", "Crochets (2)"), done)
        self.assertEqual(profiles.get("object", "Crochets"), {"wall_count": 2})
        self.assertEqual(settings.load_transition(), "PAUSE")                       # the one in use does not change
        self.assertEqual(len(lab.materials()), 2)
        share.install(entries, replace=True)
        self.assertEqual(profiles.get("object", "Crochets"), {"wall_count": 6, "infill_density": 45.0})
        self.assertIn("G1 Z10", settings.load_transition())
        self.assertEqual(len(lab.materials()), 2)

    def test_a_file_from_elsewhere_is_cleaned(self):
        item = {"kind": "printer", "name": " Strange \n name " * 40, "values": {"bed_x": 1e99, "bed_y": 200, "nozzle_diameter": "abc", "exec": "x", "layer_height": 0.3}}
        path = self.files / "x.celeauprofile"
        path.write_text(json.dumps({"format": share.FORMAT, "version": 1, "items": [item, {"kind": "printer_link", "name": "x", "values": {"host": "x"}}, 7][:2]}))
        e, = share.read(path)
        self.assertEqual((e.values, len(e.name) <= 120, "\n" in e.name), ({"bed_y": 200.0}, True, False))
        for text in ("", "{}", "[1]", "null", '{"format": "celeau-profiles"}', '{"format": "celeau-profiles", "version": 99, "items": []}',
                     '{"format": "celeau-profiles", "version": 1, "items": []}', "[" * 100_000, "\xff"):
            path.write_text(text, encoding="latin-1")
            with self.assertRaises(share.ShareError):
                share.read(path)
        with self.assertRaises(share.ShareError):
            share.read(self.files / "missing")

    def test_damaged_files_never_break_anything(self):
        self.fill()
        good = json.loads(share.write(self.files / "a", share.everything()).read_text(encoding="utf-8"))
        rng = random.Random(4)
        junk = [None, True, -1, 0, 1e400, float("nan"), "", "é" * 300, [], {}, [None], {"a": 1}, "10; DROP TABLE bars"]
        path = self.files / "b.celeauprofile"

        def spoil(x):
            if isinstance(x, dict) and x:
                k = rng.choice(list(x))
                if rng.random() < 0.35 or not isinstance(x[k], (dict, list)):
                    x[k] = copy.deepcopy(rng.choice(junk))
                else:
                    spoil(x[k])
            elif isinstance(x, list) and x:
                k = rng.randrange(len(x))
                if rng.random() < 0.35 or not isinstance(x[k], (dict, list)):
                    x[k] = copy.deepcopy(rng.choice(junk))
                else:
                    spoil(x[k])
        read = 0
        for n in range(150):
            data = json.loads(json.dumps(good))
            for _ in range(rng.randint(1, 12)):
                spoil(data["items"] if rng.random() < 0.95 else data)
            path.write_text(json.dumps(data), encoding="utf-8")
            with tempfile.TemporaryDirectory() as tmp:
                self.computer(tmp)
                try:
                    entries = share.read(path)
                except share.ShareError:
                    continue
                read += 1
                share.install(entries, replace=n % 2 == 0)
                for e in share.everything():                                        # all of it can still be used
                    if e.kind in share.PROFILES:
                        for k, v in profiles.get(e.kind, e.name).items():
                            self.assertEqual(schema.coerce(k, v), v)
                for m in lab.materials():
                    lab.results(lab.bars(m["id"]))
                settings.load_options()
        self.assertGreater(read, 60)


if __name__ == "__main__":
    unittest.main()
