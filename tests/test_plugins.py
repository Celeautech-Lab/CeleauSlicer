"""Plugins of other people: read, installed, loaded, and kept from doing harm by mistake."""
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]
import extras  # noqa: E402,F401
import plugins  # noqa: E402
from slicer import schema  # noqa: E402
from slicer.limits import Reach  # noqa: E402

OURS = ROOT / "assets" / "plugins"
HEAD = """
from celeau_plugin import choice, number, text, yes_no
ID = "demo"
TITLE = "Demo"
TIP = "A test"
VERSION = "1.2"
AUTHOR = "Someone"
LICENSE = "GPL-3.0"
API = 1
"""


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.env = {k: tmp.name for k in ("XDG_CONFIG_HOME", "APPDATA", "HOME")}
        env = mock.patch.dict(os.environ, self.env)
        env.start()
        self.addCleanup(env.stop)
        self.addCleanup(plugins.ALL.clear)

    def plugin(self, body="", name="demo.py", head=HEAD):
        path = self.dir / name
        path.write_text(head + textwrap.dedent(body), encoding="utf-8")
        return path

    def run_it(self, code, *args, **env):
        """In a new process, as when the application starts again: plugins are read once."""
        start = f"import sys; sys.path[:0] = {[str(ROOT / 'src'), str(ROOT / 'tests')]!r}\n"
        p = subprocess.run([sys.executable, "-W", "ignore", "-c", start + textwrap.dedent(code), *map(str, args)], capture_output=True, text=True,
                           env={**os.environ, "QT_QPA_PLATFORM": "offscreen", **env}, timeout=120)
        self.assertEqual(p.returncode, 0, p.stderr[-3000:])
        return p.stdout


class Reading(Base):
    def test_nothing_runs_before_the_agreement(self):
        path = self.plugin(f"open({str(self.dir / 'ran')!r}, 'w')\n")
        info = plugins.read(path)
        self.assertEqual((info.id, info.title, info.license, info.version), ("demo", "Demo", "GPL-3.0", "1.2"))
        plugins.install(path)
        self.assertFalse((self.dir / "ran").exists())

    def test_what_it_uses_is_said(self):
        self.assertEqual(plugins.read(self.plugin("import numpy as np\nimport math\n")).uses, [])
        for code, word in (("import socket", "network"), ("from urllib.request import urlopen", "network"), ("def f():\n    import subprocess", "other programs"),
                           ("import os\nos.system('x')", "other programs"), ("open('a')", "files"), ("eval('1')", "code"), ("from PySide6.QtNetwork import QTcpSocket", "network"),
                           ("from slicer import job", "inside"), ("import ui.dialogs", "inside")):
            with self.subTest(code):
                self.assertTrue(any(word in u for u in plugins.read(self.plugin(code)).uses))
        info = plugins.read(self.plugin("SETTINGS = [number('a', 'A', 1, 0, 2)]\ndef gcode(text, job):\n    return text\n"))
        self.assertEqual((info.settings, info.does), (True, ["gcode"]))

    def test_refused(self):
        for head, word in ((HEAD.replace('LICENSE = "GPL-3.0"', ""), "LICENSE"), (HEAD.replace("API = 1", "API = 99"), "newer version"),
                           (HEAD.replace('ID = "demo"', 'ID = "../x"'), "ID"), ("def (", "not a Python file"), ("print(1)", "not a plugin")):
            with self.subTest(word), self.assertRaisesRegex(plugins.PluginError, word):
                plugins.read(self.plugin(head=head))
        (self.dir / "a.txt").write_text("x")
        with self.assertRaisesRegex(plugins.PluginError, r"\.py"):
            plugins.read(self.dir / "a.txt")
        (self.dir / "bad.zip").write_bytes(b"no")
        with self.assertRaisesRegex(plugins.PluginError, "cannot be read"):
            plugins.read(self.dir / "bad.zip")
        with zipfile.ZipFile(self.dir / "out.zip", "w") as z:
            z.writestr("plugin.py", HEAD)
            z.writestr("../../evil.py", "x")
        with self.assertRaisesRegex(plugins.PluginError, "outside"):
            plugins.install(self.dir / "out.zip")
        self.assertEqual(plugins.ALL, {})

    def test_ours_are_right(self):
        for path in OURS.glob("*.py"):
            info = plugins.read(path)
            self.assertEqual((info.uses, info.license, info.api), ([], "MIT", 1))


class Limits(unittest.TestCase):
    c = {**schema.defaults(), "bed_x": 200.0, "bed_y": 200.0, "bed_z": 200.0}

    def refuse(self, text, word, was="G90\nG1 X10 Y10 Z0.2\nM104 S210"):
        with self.assertRaisesRegex(ValueError, word):
            Reach.of(was).widen(self.c).check(text)

    def test_compared_with_what_was_given(self):
        Reach.of("G1 X-5 Z0.2\nM109 S230").widen(self.c).check("G1 X-5 Z0.2\nM109 S230\nG91\nG1 Z5\nG90\nM300")
        self.refuse("M104 S260", "above the 215 °C")
        self.refuse("M140 S90", "heats the bed")
        self.refuse("G90\nG1 X240", "moves to X 240")
        self.refuse("G90\nG1 X10 Z1\nG91\nG1 Z-3", "moves to Z -2")
        self.refuse("G28", "homes")
        self.refuse("; BODYSTART\n", "marks")
        Reach.of("G28").widen(self.c).check("; G28 is in a comment\nG28")


class Loaded(Base):
    SLICE = """
        import extras, plugins, shapes
        from slicer import job
        from slicer.project import Item, Project
        p = Project()
        p.plates[0].items.append(Item("a", p.add_mesh(shapes.box(20, 20, 4)), [[100, 100]]))
        """

    def slice(self, body, more=""):
        plugins.install(self.plugin(body))
        return self.run_it(self.SLICE + more + """
        try:
            job.slice_plate(p, p.plates[0])
            print(p.plates[0].gcode)
        except Exception as exc:
            print("FAILED", type(exc).__name__, exc)
        """)

    def test_settings_and_code_before_a_layer(self):
        plugins.install(OURS / "starter.py")
        out = self.run_it(self.SLICE + """
        key = p.slice_key(p.plates[0])
        p.config["process"]["user_height_beep_height"] = 2.0
        assert p.slice_key(p.plates[0]) != key
        job.slice_plate(p, p.plates[0])
        g = p.plates[0].gcode
        assert g.splitlines()[1].startswith("; plugin = height_beep 1.0 ("), g[:200]
        assert g.count("M300 S880") == 3 and "; user_height_beep_height = 2" in g
        before = g[:g.index("M300")]
        import re
        print("Z", re.findall(r"^G[01] .*?Z([\\d.]+)", before, re.M)[-1])
        p.config["process"]["user_height_beep_height"] = 50.0
        print(p.problems(p.plates[0]))
        import sys
        p.save(sys.argv[1])
        """, self.dir / "s.celeau")
        self.assertIn("Z 2\n", out)                                 # once the layer that ends at 2 mm is done
        self.assertIn("Beep at a height: the beep is above the parts, you will not hear it", out)
        data = json.loads(zipfile.ZipFile(self.dir / "s.celeau").read("project.json"))
        self.assertEqual(data["plugins"], [["height_beep", "Beep at a height", "1.0"]])
        # opened without the plugin: said, and kept in the file
        plugins.switch("height_beep", False)
        out = self.run_it("""
        import sys
        from slicer.project import Project
        p = Project.load(sys.argv[1])
        print(p.problems(p.plates[0]), p.to_json()["plugins"])
        """, self.dir / "s.celeau")
        self.assertIn("Made with the plugin “Beep at a height” 1.0, which is not here", out)
        self.assertIn("[['height_beep', 'Beep at a height', '1.0']]", out)

    def test_the_code_of_a_plate(self):
        out = self.slice("""
            SETTINGS = [text("word", "Word", "hello")]
            def gcode(text, job):
                assert job.slicer["bed_x"] == 220 and "word" not in job.slicer
                return text.replace("; BODYEND", "; " + job.settings["word"] + "\\n; BODYEND")
            """)
        self.assertIn("; hello\n; BODYEND", out)

    def test_a_dangerous_or_broken_one_is_named(self):
        for body, word in (("return text + 'M104 S300\\n'", "it heats the nozzle to 300"), ("return text + 'G90\\nG1 X900\\n'", "it moves to X 900"),
                           ("return text.replace('; BODYEND', '')", "it changes the marks"), ("return None", "did not give any G-code"),
                           ("raise KeyError('oops')", "KeyError"), ("import sys; sys.exit(3)", "SystemExit")):
            with self.subTest(body):
                out = self.slice(f"def gcode(text, job):\n    {body}\n")
                self.assertTrue(out.startswith("FAILED EngineError The plugin “Demo” failed: "), out[:300])
                self.assertIn(word, out)
        self.assertIn("homes", self.slice("def before_layers(job):\n    return [(1, 'G28 Z')]\n"))

    def test_one_that_does_not_start(self):
        for body, word in (("1 / 0", "ZeroDivisionError: division by zero (line "), ("import nothing_like_that", "ModuleNotFoundError"), ("raise SystemExit(1)", "SystemExit"),
                           ("SETTINGS = [('a', 1)]", "SETTINGS"), ("SETTINGS = [number('a', 'A', 5, 0, 2)]", "out of its limits")):
            with self.subTest(body):
                plugins.install(self.plugin(body))
                out = self.run_it("import extras, plugins; print(plugins.ALL['demo'].loaded, plugins.ALL['demo'].error, 'user_demo' in extras.ALL)")
                self.assertIn(word, out)
                self.assertTrue(out.startswith("False") and out.rstrip().endswith("False"))

    def test_changed_after_the_agreement(self):
        plugins.install(self.plugin())
        look = "import extras, plugins; print(plugins.ALL['demo'].loaded, plugins.ALL['demo'].error)"
        self.assertTrue(self.run_it(look).startswith("True"))
        self.assertTrue(self.run_it(look).startswith("True"))              # nothing is written beside it
        place = plugins.folder() / "demo" / "plugin.py"
        place.write_text(place.read_text() + "\nx = 1\n")
        self.assertIn("False Its files changed", self.run_it(look))

    def test_archive_removal_and_skipping(self):
        with zipfile.ZipFile(self.dir / "p.zip", "w") as z:
            z.writestr("demo-1.2/plugin.py", HEAD + "from .other import word\nTITLE2 = word\n")
            z.writestr("demo-1.2/other.py", "word = 'w'\n")
        plugins.install(self.dir / "p.zip")
        look = "import extras, plugins; print(plugins.ALL['demo'].loaded, plugins.ALL['demo'].error, plugins.SKIPPED)"
        self.assertEqual(self.run_it(look).split(), ["True"])
        self.assertEqual(self.run_it(look, CELEAUSLICER_NO_PLUGINS="asked").split(), ["False", "asked"])
        # a start that does not end leaves its mark, the next one goes without them
        self.run_it("import plugins; plugins.begin()")
        self.assertEqual(self.run_it("import plugins; plugins.begin()\n" + look).split(), ["False", "failed"])
        plugins.ready()
        self.assertEqual(self.run_it("import plugins; plugins.begin(); plugins.ready()\n" + look).split(), ["True"])
        extras.save("user_demo", {"a": 1})
        plugins.remove("demo")
        self.assertFalse((plugins.folder() / "demo").exists() or extras.load("user_demo"))
        self.assertEqual(self.run_it("import extras, plugins; print(plugins.ALL)").strip(), "{}")

    def test_trial_without_installing(self):
        out = self.run_it("import extras, plugins; e = plugins.ALL['demo']; print(e.loaded, e.trial)", CELEAUSLICER_TRY_PLUGIN=str(self.plugin()))
        self.assertEqual(out.split(), ["True", "True"])

    def test_it_cannot_change_our_texts(self):
        plugins.install(self.plugin('FRENCH = """\nCancel => Imprimer\nA test => Un essai\nbroken line\n"""\n'))
        out = self.run_it("from ui import i18n; i18n.set_language('fr'); print(i18n.tr('Cancel'), '|', i18n.tr('A test'))")
        self.assertEqual(out.strip(), "Annuler | Un essai")

    def test_in_the_window(self):
        plugins.install(OURS / "wedge.py")
        plugins.install(self.plugin("""
            def start(app):
                app.add_tool("Bang", lambda: 1 / 0)
                app.add_tool("Set", lambda: (app.set("a", 3, app.plate.parts[0]), app.set("layer_height", 0.15)))
                raise ValueError("late")
            SETTINGS = [number("a", "A", 1, 0, 9, per_object=True)]
            """))
        out = self.run_it("""
        import settings
        from unittest import mock
        from slicer import profiles
        settings.save_language("en")
        profiles.save("printer", "P", profiles.printer("klipper", "direct", bed_x=220, bed_y=220, bed_z=250, nozzle_diameter=0.4))
        from gui import create_app
        app, w = create_app(["test"]); w.show()
        w.ws.set_preset("printer", "P")
        import plugins, extras
        from ui import dialogs, plugin_app
        from ui.dialogs import Dialog
        tools = {a.text(): a for a in w.prepare_page.more_menu.actions()}
        def ok(d):
            d.result_key = "ok"
        with mock.patch.object(Dialog, "exec", ok):
            tools["Wedge…"].trigger()
        item = w.ws.plate.items[0]
        print(item.name, [round(float(v), 2) for v in w.ws.project.size(item)], extras.load("user_wedge")["length"])
        said = []
        with mock.patch.object(dialogs, "error", lambda _p, title, text: said.append((title, text))):
            tools["Bang"].trigger()
        print(said)
        tools["Set"].trigger()
        print(item.overrides, w.ws.project.config["process"]["layer_height"])
        print(plugins.ALL["demo"].error)
        w.go_to(w.plugins_page); app.processEvents()
        print(sorted(k for k in w.plugins_page.lines if k.startswith("user_")))
        import numpy as np
        from slicer import engine
        n = w.ws.project.geometry(item)
        v = np.einsum("ij,ij->i", n[:, 0], np.cross(n[:, 1], n[:, 2])).sum() / 6
        print(round(float(v)))                       # closed, and turned outwards: 60 x 30 x (1 + 10) / 2
        w.ws._saved = w.ws._state()[0]; w.close()
        """)
        lines = out.splitlines()
        self.assertEqual(lines[0], "Wedge [60.0, 30.0, 10.0] 60.0")
        self.assertIn("The plugin “Demo” failed", lines[1])
        self.assertIn("ZeroDivisionError", lines[1])
        self.assertEqual(lines[2], "{'user_demo_a': 3.0} 0.15")
        self.assertIn("ValueError: late", lines[3])
        self.assertEqual(lines[4], "['user_demo', 'user_wedge']")
        self.assertEqual(lines[5], "9900")


try:
    from extra_window import WindowCase, shapes
except unittest.SkipTest:
    WindowCase = None

if WindowCase is not None:
    class Page(WindowCase):
        def test_switch_restart_and_come_back(self):
            page = self.w.plugins_page
            self.w.go_to(page)
            self.assertTrue(page.wait.isHidden())
            line = page.lines["curved_tops"]
            line.switch.click()
            self.assertFalse(page.wait.isHidden())
            line.switch.click()
            self.assertTrue(page.wait.isHidden())                       # back to what it was: nothing to do
            line.switch.click()
            self.assertFalse(extras.on("curved_tops"))
            self.add(shapes.box(20, 20, 5))
            self.w.ws.add_plate("Second")
            page.restart.click()
            self.assertTrue(self.w.restarting and not self.w.isVisible())
            _app, w = self.start()
            self.assertTrue(w.reopen())
            self.assertEqual(([p.name for p in w.ws.project.plates], w.ws.current, w.ws.path, w.ws.is_dirty()), (["Part", "Second"], 1, None, True))
            self.assertFalse(w.reopen())                                # once

        def fake(self, on: bool, title: str = "Test"):
            """An external plugin that changes the G-code and has a setting, as if it had been loaded."""
            from types import SimpleNamespace
            info = plugins.Info("noise", title, "Tip", "1.0", "Test", "MIT", 1)
            plugins.ALL["noise"] = plugins.External(info, on, loaded=on)
            self.addCleanup(plugins.ALL.clear)
            self.addCleanup(extras.ALL.pop, "user_noise", None)
            if on:
                extras.ALL["user_noise"] = SimpleNamespace(EXTERNAL=plugins.ALL["noise"], PLUGIN=True, GROUP="user", MARK="noise", FRENCH="", TITLE=title, TIP="Tip", ORDER=100)
            else:
                extras.ALL.pop("user_noise", None)

        def after_restart(self):
            self.w.restart()
            _app, w = self.start()
            self.assertTrue(w.reopen())
            return w

        def test_turned_off_on_purpose_is_not_missing(self):
            self.fake(True)
            self.add(shapes.box(20, 20, 5))
            self.assertEqual(self.w.ws.project.plugins(), [["noise", "Test", "1.0"]])
            self.w.plugins_page.refresh()
            self.w.restart()
            self.fake(False)
            _app, w = self.start()
            self.assertTrue(w.reopen())
            self.assertEqual(w.ws.project.lacks, [])

        def test_still_missing(self):
            row = ["other", "Other", "2"]
            self.w.ws.project.lacks = [row]                             # a file of someone else: said again after a restart
            self.add(shapes.box(20, 20, 5))
            w = self.after_restart()
            self.assertEqual(w.ws.project.lacks, [row])
            w.ws.save(self.dir / "s.celeau")                            # the user was told: from now on, without it
            self.assertEqual((w.ws.project.lacks, w.ws.is_dirty()), ([], False))

        def test_on_but_broken(self):
            self.fake(True)
            self.add(shapes.box(20, 20, 5))
            self.w.restart()
            self.fake(False)
            plugins.ALL["noise"].on = True                              # it should run, and does not
            _app, w = self.start()
            self.assertTrue(w.reopen())
            w.ws.save(self.dir / "s.celeau")
            self.assertEqual(w.ws.project.lacks, [["noise", "Test", "1.0"]])

        def test_names_are_not_translated(self):
            from PySide6.QtWidgets import QLabel

            from ui import i18n
            from ui.plugins_page import AgreeDialog
            i18n.set_language("fr")
            self.addCleanup(i18n.set_language, "en")
            self.assertNotEqual(i18n.tr("Cancel"), "Cancel")            # words that the application knows
            info = plugins.Info("noise", "Print", "Layers", "1.0", "Cancel", "Close", 1, uses=["the network", "other programs"], settings=True,
                                does=["gcode"], french={"Layers": "Mes couches"})
            dlg = AgreeDialog(self.w, info)
            said = [x.text() for x in dlg.findChildren(QLabel)]
            for text in ("Print  1.0", "Mes couches", "Par Cancel. Licence du plugin : Close.", "Ce qu'il fait : ajoute des réglages, modifie le G-code de tous les plateaux.",
                         "Ce que son code utilise :\n•  le réseau\n•  d'autres programmes"):
                self.assertIn(text, said)

        def test_the_list_does_not_move(self):
            page = self.w.plugins_page
            self.w.go_to(page)
            self.app.processEvents()
            line = page.lines["curved_tops"]
            before = line.switch.mapTo(self.w, line.switch.rect().center())
            line.switch.click()
            self.app.processEvents()
            self.assertFalse(page.wait.isHidden())
            self.assertEqual(line.switch.mapTo(self.w, line.switch.rect().center()), before)

        def test_language_asks_for_a_restart(self):
            page, asked = self.w.settings_page, []
            page.restart_wanted.connect(lambda: asked.append(1))
            page.restart_wanted.disconnect(self.w.restart)
            page.language.changed.emit("fr")
            self.assertFalse(page.restart.isHidden())
            page.restart.click()
            self.assertEqual(asked, [1])
            page.language.changed.emit("en")
            self.assertTrue(page.restart.isHidden())

        def test_a_window_waits_for_the_new_program(self):
            from PySide6.QtCore import QTimer
            from PySide6.QtWidgets import QApplication, QLabel

            import gui
            kept, seen = self.dir / "kept.celeau", []
            kept.write_text("x", encoding="utf-8")

            def look():
                seen.append([x.text() for b in QApplication.topLevelWidgets() if b.isVisible() and b is not self.w for x in b.findChildren(QLabel)])
                kept.unlink()
            QTimer.singleShot(200, look)
            gui.wait_for(kept, 10)
            self.assertTrue(any("starting again" in t for t in seen[0]))
            kept.write_text("x", encoding="utf-8")
            gui.wait_for(kept, 0.3)                                     # the new program never came: not for ever

        def test_plugins_are_downloaded(self):
            from ui import places
            self.assertEqual(places.kind_of("Plugins (*.py *.zip)"), "plugin")
            self.assertEqual(places.first("plugin"), places.first("model"))

        def test_widths_follow_the_text(self):
            from ui.widgets import Snackbar
            bar = Snackbar(self.w)
            bar.show_message("Installed on this computer, and it starts with the application")
            wide = bar.width()
            self.assertLess(bar.height(), 50)                           # one line
            bar.show_message("Saved")
            self.assertLess(bar.width(), wide / 2)
            self.add(shapes.box(20, 20, 5))
            widths = []
            for title in ("A name that is really much longer than what it should be", "A"):
                self.w.ws.project.lacks = [["x", title, "1"]]
                self.w.ws.changed.emit()
                widths.append(self.w.prepare_page.problem.width())
            self.assertLess(widths[1], widths[0])

        def test_search(self):
            page = self.w.plugins_page
            self.w.go_to(page)
            page.find("spoolman")
            self.assertEqual([k for k, x in page.lines.items() if not x.isHidden()], ["spoolman"])
            page.find("zzz")
            self.assertFalse(page.nothing.isHidden())
            extras.switch("curved_tops", False)
            _app, w = self.start()
            panel = w.prepare_page.editors["series:process"]
            panel.search.setText("curved")
            self.assertFalse(panel.elsewhere.isHidden())
            panel.far_button.click()
            self.assertIs(w.stack.currentWidget(), w.plugins_page)
            self.assertFalse(w.plugins_page.lines["curved_tops"].isHidden())

        def test_settings_are_found_in_french(self):
            from ui import i18n
            i18n.set_language("fr")
            self.addCleanup(i18n.set_language, "en")
            panel = self.w.prepare_page.editors["series:process"]
            panel._texts.clear()
            panel.search.setText("hauteur premiere couche")
            self.assertFalse(panel.rows["first_layer_height"][1].isHidden())

        def test_install_asks_first(self):
            from ui.dialogs import Dialog
            from ui.plugins_page import AgreeDialog
            page, seen = self.w.plugins_page, []
            self.w.go_to(page)
            self.addCleanup(plugins.ALL.clear)

            def answer(key):
                def run(d):
                    seen.append(type(d))
                    d.result_key = key
                return run
            with mock.patch.object(Dialog, "exec", answer("cancel")):
                self.assertFalse(page.install(OURS / "wedge.py"))
            self.assertFalse(plugins.ALL)
            with mock.patch.object(Dialog, "exec", answer("install")):
                self.assertTrue(page.install(OURS / "wedge.py"))
            self.assertEqual(seen, [AgreeDialog, AgreeDialog])
            self.assertIn("user_wedge", page.lines)
            self.assertFalse(page.wait.isHidden())
            with mock.patch.object(Dialog, "exec", answer("remove")):
                page._remove("wedge")
            self.assertNotIn("user_wedge", page.lines)


if __name__ == "__main__":
    unittest.main()
