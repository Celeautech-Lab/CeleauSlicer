"""What every feature of src/extras must respect."""
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]

from extra_window import WindowCase  # noqa: E402

import extras  # noqa: E402
from slicer import schema  # noqa: E402


class Registry(unittest.TestCase):
    def test_declarations(self):
        for name, m in extras.ALL.items():
            with self.subTest(name):
                self.assertTrue(m.TITLE and m.TIP and m.ASKED and m.__doc__)
                self.assertIn(m.GROUP, extras.GROUPS)
                self.assertLess(len(m.TITLE), 46)
                french = dict(line.split(" => ", 1) for line in m.FRENCH.strip("\n").splitlines())
                for text in (m.TITLE, m.TIP):
                    self.assertIn(text, french)
                for key in extras.setting_keys(name):
                    self.assertIn(key, schema.QUIET_KEYS)

    def test_hooks_take_what_they_are_given(self):
        """A function that happens to have the name of a hook would be called as one."""
        import inspect
        given = {"carries": 1, "ranges": 1, "own": 1, "own_keys": 1, "settled": 1, "rewrite": 2, "written": 1, "lift": 1, "at_heights": 1, "is_test": 1, "eject_risks": 2, "prepare": 1, "corner": 1,
                 "suits": 1, "was_on": 0, "off_bed": 2, "closed": 1, "overlap": 3, "pack": 2, "describe": 1, "problems": 2, "facts": 3, "window": 1}
        for name, m in extras.ALL.items():
            for hook, n in given.items():
                if callable(f := getattr(m, hook, None)):
                    with self.subTest(module=name, hook=hook):
                        inspect.signature(f).bind(*[None] * n)

    def test_one_french_text_for_one_english_text(self):
        from ui.fr import TEXTS
        seen = dict(line.split(" => ", 1) for line in TEXTS.strip("\n").splitlines())
        for m in extras.ALL.values():
            for line in m.FRENCH.strip("\n").splitlines():
                en, sep, fr = line.partition(" => ")
                self.assertTrue(sep and fr.strip(), line)
                self.assertEqual(set(re.findall(r"\{\w+\}", en)), set(re.findall(r"\{\w+\}", fr)), line)
                self.assertEqual(seen.setdefault(en, fr), fr)

    def test_nothing_outside_names_them(self):
        src = Path(__file__).resolve().parents[1] / "src"
        text = "".join(p.read_text(encoding="utf-8") for p in src.rglob("*.py") if p.parent.name != "extras")
        for name in extras.ALL:
            self.assertNotIn(f"extras.{name}", text)
            self.assertNotIn(f"extras import {name}", text)

    def test_unused_settings_are_not_written(self):
        import shapes
        from slicer import job
        from slicer.project import Item, Project
        p = Project()
        key = p.add_mesh(shapes.box(10, 10, 2))
        p.plates[0].items.append(Item("a", key, [[50, 50]]))
        job.slice_plate(p, p.plates[0])
        for k in schema.EXTRA_KEYS:
            self.assertNotIn(f"; {k} =", p.plates[0].gcode)

    def test_switches(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {k: tmp for k in ("XDG_CONFIG_HOME", "APPDATA", "HOME")}):
            for name in extras.ALL:
                self.assertTrue(extras.on(name))
                extras.switch(name, False)
                self.assertNotEqual(extras.on(name), extras.is_plugin(name))       # what everyone expects has no switch
            self.assertFalse(any(getattr(m, "PLUGIN", False) for m in extras.active()))
            extras.save("x", {"a": 1})
            self.assertEqual(extras.load("x"), {"a": 1})
            self.assertEqual(extras.load("nothing"), {})
            try:
                from gui import create_app
            except ImportError:
                return
            app, w = create_app(["test"])
            w.show()
            for page in range(w.stack.count()):
                w.show_page(page)
                app.processEvents()
            panel = w.prepare_page.editors["series:process"]
            off = {k for name in extras.ALL if extras.is_plugin(name) for k in extras.setting_keys(name)}
            for key in off & set(panel.rows):
                self.assertTrue(panel.rows[key][1].isHidden(), key)
            self.assertIsNone(w.lab_page)
            w.close()

    def test_off_until_the_user_says_so(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {k: tmp for k in ("XDG_CONFIG_HOME", "APPDATA", "HOME")}), \
                mock.patch.object(extras, "DEFAULT", False):
            import settings
            wanted = {n for n in extras.ALL if extras.is_plugin(n)}
            self.assertTrue({"engineer", "curved_tops", "print_queue", "spoolman", "arc_overhangs"} <= wanted)
            self.assertFalse({"print_check", "bed_shape", "holes", "fit_bed", "raft", "feed", "lettering"} & wanted)      # safety, and what any slicer has
            self.assertEqual({n for n in extras.ALL if not extras.on(n)}, wanted)
            extras.switch("curved_tops", True)
            self.assertTrue(extras.on("curved_tops"))
            settings.save_options(engineer_mode=True)              # chosen before the plugins
            self.assertTrue(extras.on("engineer"))
            extras.switch("engineer", False)
            self.assertFalse(extras.on("engineer"))

    def test_the_useful_ones_are_proposed(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {k: tmp for k in ("XDG_CONFIG_HOME", "APPDATA", "HOME")}), \
                mock.patch.object(extras, "DEFAULT", False):
            seen = {"config": schema.defaults(), "filaments": 1, "links": set(), "printers": 1, "camera": False, "series": False, "used": set()}
            self.assertEqual(extras.suggested(seen), {})
            got = extras.suggested({**seen, "links": {"moonraker"}, "series": True, "used": {"brick_layers"}, "config": {**seen["config"], "eject_enable": True, "nozzle_diameter": 1.0}})
            self.assertEqual(set(got), {"brick", "bed_mesh", "skip_object", "belt_peel", "coast", "restart_extra", "klipper_control"})
            extras.switch("brick", True)
            self.assertNotIn("brick", extras.suggested({**seen, "used": {"brick_layers"}}))


class End(WindowCase):
    def test_a_print_is_over(self):
        seen = []
        self.w.printer_page.stopped.connect(lambda _s, state: seen.append((state.state, state.file)))
        s = self.printer()
        self.tell(s, "standby")
        self.assertEqual(seen, [])                                  # nothing was under way
        self.tell(s, "busy")
        self.tell(s, "standby")
        self.assertEqual(seen, [])                                  # a homing is not a print
        self.tell(s, "printing", file="a.gcode", progress=0.99)
        self.tell(s, "standby")                                     # the printer forgot the print
        self.tell(s, "standby")
        self.tell(s, "printing", file="b.gcode", progress=0.4)
        self.tell(s, "standby")
        self.tell(s, "printing", file="c.gcode", progress=0.4)
        self.tell(s, "paused", file="c.gcode", progress=0.4)
        self.tell(s, "error", file="c.gcode")
        self.tell(s, "complete", file="c.gcode")
        self.assertEqual(seen, [("complete", "a.gcode"), ("cancelled", "b.gcode"), ("error", "c.gcode")])


if __name__ == "__main__":
    unittest.main()
