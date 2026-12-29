"""Every text shown by the interface has its French version."""
import os
import re
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
try:
    import PySide6.QtWidgets  # noqa: F401
except ImportError:
    raise unittest.SkipTest("PySide6 not installed") from None

import shapes  # noqa: E402
import snippets  # noqa: E402
from slicer import mesh_io, schema  # noqa: E402
from ui import i18n  # noqa: E402
from ui.fr import TEXTS  # noqa: E402
import extras  # noqa: E402

extras.DEFAULT = True           # every plugin is on

SAME = {"X", "Y",   # identical in both languages, names and codes
    "Filament", "Transition", "Planning", "Documentation", "OK", "Copies", "Cycles", "Cycle", "Occurrences", "Position", "Rotation",
    "Type", "Slicer", "Support", "Supports", "Claude", "Claude Code", "ChatGPT", "Gemini", "Gemini CLI", "Pause", "Triangles", "Normal", "Pressure advance", "Machine", "Firmware", "Klipper", "Marlin", "Smoothieware", "Smoothie", "Repetier", "RepRap (Duet)", "RepRapFirmware (Duet)",
    "PLA", "PETG", "TPU", "ASA", "ABS", "G-code", "XYZ", "CSV…", "PDF…", "Boost", "System", "0.20 mm Standard",
    "cube", "machine", "BODYSTART", "BODYEND", "Français", "English", "CeleauSlicer", "Default"}


class ByDefault(unittest.TestCase):
    def test_english_until_the_user_chooses(self):
        from PySide6.QtCore import QLocale

        import settings
        french = QLocale(QLocale.Language.French)
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {k: tmp for k in ("XDG_CONFIG_HOME", "APPDATA", "HOME")}), \
                mock.patch.object(QLocale, "system", staticmethod(lambda: french)):
            self.assertEqual(i18n.choose(settings.load_language()), "en")
            settings.save_language("system")
            self.assertEqual(i18n.choose(settings.load_language()), "fr")
            settings.save_language("fr")
            self.assertEqual(settings.load_language(), "fr")


class French(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self._before = i18n.language
        i18n.set_language("fr")

    def tearDown(self):
        i18n.set_language(self._before)

    def test_catalogue_is_consistent(self):
        seen = set()
        for line in TEXTS.strip("\n").splitlines():
            en, sep, fr = line.partition(" => ")
            self.assertTrue(sep and fr.strip(), line)
            self.assertFalse(en in seen, f"twice: {en}")
            seen.add(en)
            self.assertEqual(set(re.findall(r"\{\w+\}", en)), set(re.findall(r"\{\w+\}", fr)), line)
            self.assertEqual(en.count("\\n"), fr.count("\\n"), line)

    def test_settings_and_snippets(self):
        for s in schema.SETTINGS:
            for text in (s.label, s.tip, s.page, s.group, *(t for _k, t in (s.choices or ()))):
                self.assertTrue(not text or text in SAME or text in i18n._exact, text)
        for title, description, _code in snippets.SNIPPETS:
            self.assertIn(title, i18n._exact)
            self.assertIn(description, i18n._exact)

    def test_uses(self):
        """What the simple mode says about parts of every kind."""
        import numpy as np
        from slicer import eject, profiles, usage
        from slicer.project import Item, Project
        table = np.concatenate([shapes.box(8, 8, 15), shapes.box(40, 40, 4) + [0, 0, 15]])
        for filament in ("Generic PLA", "Generic TPU", "Generic ABS", "Generic PETG"):
            p = Project({"printer": profiles.printer("klipper", "direct", bed_x=220, bed_y=220, bed_z=250, nozzle_diameter=0.4), "filament": profiles.get("filament", filament)})
            for tri in (table, table + [0, 0, 0.5], shapes.box(120, 20, 6), shapes.box(5, 5, 60), shapes.cylinder(20, 40)):
                item = Item("Q", p.add_mesh(tri), [[110.0, 110.0]])
                p.plates[0].items = [item]
                shape = usage.look(p.geometry(item), *eject.footprint(p, item))
                for use in usage.USES:
                    d = usage.decide(p, p.plates[0], item, use, shape)
                    for text in (usage.USES[use]["title"], usage.USES[use]["text"], *(t for pair in d.why for t in pair), *d.advice):
                        self.assertTrue(i18n.tr(text) != text or text in SAME, text)

    def test_values_and_lists(self):
        self.assertEqual(i18n.tr("Layer 3/20 · Z 0.6 mm"), "Couche 3/20 · Z 0.6 mm")
        self.assertEqual(i18n.tr("Pin: outside the bed"), "Pin : hors du plateau")
        self.assertEqual(i18n.tr("Pin.gcode"), "Pin.gcode")
        i18n.set_language("en")
        self.assertEqual(i18n.tr("Cancel"), "Cancel")

    def simple_and_shared(self, app, w, folder):
        """Simple mode for every use, menus of the settings, files of profiles."""
        import share
        from slicer import profiles, usage
        from ui.share_dialog import ExportDialog, ImportDialog
        page = w.prepare_page
        w.ws._saved = w.ws._state()[0]
        w.new()
        page.add_files([folder / "Qqa.stl", folder / "Qqb.stl"])
        profiles.save("object", "Qqo", {"wall_count": 5})
        for bar in page.bars.values():
            bar._fill_apply()
            bar._fill_profiles()
            bar.copy()
            bar.paste()
        w.settings_page.set_level("simple")

        def settle():
            page.simple.update_all()
            end = time.time() + 20
            while (page.simple._task is not None or page.simple._timer.isActive()) and time.time() < end:
                app.processEvents()
        settle()
        for use in (*usage.USES, usage.PROFILE + "Qqo"):
            page.simple.pick(use)
            settle()
        w.ws.select({(w.ws.plate.items[0].id, 0)})
        page.simple.pick("strong")
        settle()
        self.assertIn("Pièce solide", page.simple.list.item(0).text())
        file = share.write(folder / "Qqs", share.everything())
        profiles.save("object", "Qqo", {"wall_count": 6})
        for d in (ExportDialog(w), ImportDialog(w, file, share.read(file))):
            top = [d.tree.topLevelItem(k) for k in range(d.tree.topLevelItemCount())]
            self.assertIn("Imprimantes", [t.text(0) for t in top])
            self.assertLessEqual({t.child(k).text(1) for t in top for k in range(t.childCount())}, {"", "Déjà ici", "Différent ici", "Pas encore ici"})
            d.close()
        w.settings_page.set_level("complete")
        self.assistant(w, folder)

    def benches(self, app, w):
        """Every test bench, its refusals, and the choice of the best one."""
        from slicer import bench
        from ui.bench_dialog import BenchDialog, ResultDialog
        d = BenchDialog(w, w.ws.project)

        def draw():
            d._timer.stop()
            d._draw()
            while d._task is not None:
                app.processEvents()
        for n, r in enumerate(bench.RECIPES):
            d.list.setCurrentRow(n)
            draw()
            made = bench.build(w.ws.project, r.key, d.a.axis(), d.b.axis(), d._shape(), i18n.tr)
            best = ResultDialog(w, w.ws.project, made[0])
            best.choose(0, 0)
            best.close()
        for shape, a, b in (("tower", "fan_max", "nozzle_temperature"), ("tile", "seam_position", "ironing"), ("tower", "layer_height", None), ("tile", "z_hop", "fan_max"), ("tile", "z_hop", "z_hop")):
            d.shape.setCurrentIndex(d.shape.findData(shape))
            for box, key in ((d.a, a), (d.b, b)):
                box.shape = shape
                box.setting.setCurrentIndex(box.setting.findData(key))
                box._show(key)
            draw()
        d.list.setCurrentRow([r.key for r in bench.RECIPES].index("flow"))
        d.a.count.setValue(16)
        d.b.setting.setCurrentIndex(d.b.setting.findData("outer_wall_speed"))
        d.b._chosen()
        d.b.count.setValue(16)
        draw()
        d.a.low.setValue(1.0)
        d.a.high.setValue(1.0)
        draw()
        d.reject()
        w.ws.add_plates(made)
        w.show_page(0)

    def plans(self, app, w, folder):
        """New plan of every kind, results, charts, best settings."""
        from slicer import trials
        from ui import plans_view
        from ui.plan_dialog import PlanDialog
        view = w.lab_page.plans
        d = PlanDialog(w, w.ws.project, {"Qqx"}, "Qqobj")
        for goal in ("screen", "understand", "optimize"):
            d.goal._buttons[goal].click()
        for text in ("Qqx", "", "Qqp"):
            d.name.setText(text)
        for n in range(d.piece.count()):
            d.piece.setCurrentIndex(n)
            d._piece()
        d.result.setText("")
        d.result.setText("Qqf")
        d.add("layer_height")
        d.factors[-1].setting.setCurrentIndex(d.factors[-1].setting.findData("infill_pattern"))
        d.factors[-1].chosen()
        d.factors[-1].menu.actions()[2].setChecked(True)
        for n in range(d.list.count()):
            d.list.setCurrentRow(n)
        d.remove(d.factors[-1])
        row = d.factors[-1]
        row.setting.setCurrentIndex(row.setting.count() - 1)
        row.chosen()
        row.name.setText("Qqdry")
        row.words.setText("sec")
        row.words.setText("sec; humide")
        d.add()
        d.add()
        d.add()
        for n in range(d.list.count()):
            d.list.setCurrentRow(n)
        d.repeats_line[1].setValue(10)
        d.reject()
        e = trials.Experiment("Qqplan", [trials.Factor("nozzle_temperature", "", [200.0, 230.0]), trials.Factor("layer_height", "", [0.12, 0.28]), trials.Factor("infill_pattern", "", ["grid", "gyroid"], True)],
                              [trials.Response("Qqf", "N"), trials.Response("Qqt", "min", "min", auto="time")], "full", "tile")
        e.plan()

        def settle():
            while view._task is not None:
                app.processEvents()
        view.make(e)
        settle()
        w.go(w.lab_page)
        w.lab_page.view._buttons["plans"].click()

        def look():
            for key in view.kind._buttons:
                view.kind._buttons[key].click()
                view.stack.currentWidget().grab()
            view.pair[0].setCurrentIndex(2)
            view._show_together()
            view.plots["together"].grab()
        for how in range(4):
            for r in view.e.runs:
                a, b, c = (f.code(v) for f, v in zip(view.e.model(), r.values))
                r.results["Qqf"] = [0.0, 50 + 5 * a + 0.01 * r.number, 50 + 5 * a - 3 * b + 2 * a * b + 0.1 * (r.number % 3) + 4 * c, r.number * 7 % 5][how]
            view._results_changed()
            look()
        view.confirm()
        settle()
        for value in (50.0, 500.0):
            for r in view.e.runs:
                if r.check:
                    r.results["Qqf"] = value
            view._results_changed()
        view._wish(0, "target")
        view.e.responses[0].target = 1e6
        view._show_best()
        with mock.patch.object(plans_view.QFileDialog, "getSaveFileName", return_value=(str(folder / "Qqplan.csv"), "")):
            view.export()
        with mock.patch.object(plans_view.QFileDialog, "getOpenFileName", return_value=(str(folder / "Qqplan.csv"), "")):
            view.load()
        view.write()
        self.assertIn("pièces", view.about.text())

    def assistant(self, w, folder):
        """Card, dialogs and messages of the assistant."""
        import assistant
        from ui.assistant_page import AssistantCard, CodeDialog, ConnectDialog
        a, card = w.assistant, w.findChild(AssistantCard)
        a.config = assistant.Config(on=True, address="https://qq.qq.ts.net", folders=[str(folder / "Qqf")])
        a.keys.entries = [{"id": "a", "name": "Qqa", "kind": "key", "used": 1.0, "tokens": []}, {"id": "b", "name": "Qqb", "kind": "key", "used": None, "tokens": []}]
        for level in assistant.LEVELS:
            a.config.level = level
            card.refresh()
        for tool in ("get_status", "prepare_print"):
            a.bench.acted.emit("", tool)
        code = CodeDialog(w, a)
        code._look()
        a.keys.close_invite()
        code._look()
        code.done(0)
        d = ConnectDialog(w, a)
        for which in d.which._buttons:
            for where in d.where._buttons:
                d.which._buttons[which].setChecked(True)
                d.where._buttons[where].setChecked(True)
                d._fill()
        d.which._buttons["other"].setChecked(True)
        d._key()
        for text in ("x", "https://qq.qq.ts.net", ""):
            d._address(text)
        d.close()
        for text in ("Qq prepares a print", "Qq asks to start a print", "On Qq, sliced for Qq", "1h 35m, 22.2 g of Qq", "Start this print?", "Refuse", "Send and print", "Qq received", "Qq and 2 more",
                     "Order read: the parts are being prepared", "No order to read", "The order was not prepared", "The order is not right: Qq. Send this message to the AI",
                     "The order cannot be read: it is cut. Ask the AI to write it again", "Where is Qq.stl?", "Another program, or another window of CeleauSlicer, already uses the port 17615",
                     "The printer heats and moves at once. Check that the bed is empty and clean and that the right filament is loaded.", "Saved. Join it to the first message of a conversation",
                     "Copied. Paste it at the start of a conversation", "Saved. Open it with Claude for desktop. Make it again if you move CeleauSlicer"):
            self.assertNotEqual(i18n.tr(text), text)

    def test_every_page(self):
        missing = set()
        real = i18n.tr.__wrapped__

        def spy(text):
            out = real(text)
            words = re.sub(r"\{\w+\}|<SET_…>", "", text)
            if out == text and text not in SAME and text not in i18n._exact and re.search("[a-z]{3}", words):
                missing.add(text)
            return out
        spy.cache_clear = lambda: None
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {k: tmp for k in ("XDG_CONFIG_HOME", "APPDATA", "HOME")}), \
                mock.patch.object(i18n, "tr", spy):
            import settings
            settings.save_language("fr")
            from slicer import profiles
            profiles.save("printer", "Qqp", profiles.printer("klipper", "direct", bed_x=220, bed_y=220, bed_z=250, nozzle_diameter=0.4))
            settings.save_transition("PAUSE")
            from gui import create_app
            from ui.eject_dialog import EjectDialog
            from ui.fill_dialog import FillDialog
            from ui.generate_dialog import GenerateDialog
            app, w = create_app(["test"])
            w.show()
            folder = Path(tmp)
            for name, tri in (("Qqa.stl", shapes.box(30, 20, 4)), ("Qqb.stl", shapes.box(4, 20, 60))):
                mesh_io.write_stl(folder / name, tri)
            w.prepare_page.add_files([folder / "Qqa.stl"])
            w.ws.add_plate("Qqc")
            w.prepare_page.add_files([folder / "Qqb.stl"])
            w.ws.plate.count = 2
            w.ws.commit()
            w.prepare_page.select_all()
            for scope, box in w.prepare_page.presets.items():       # shown in French, stored in English
                self.assertEqual(box.currentData(), w.ws.project.presets[scope])
            self.assertEqual(w.prepare_page.presets["filament"].currentText(), "PLA générique")
            self.assertIn("part", [w.prepare_page.kind.itemData(k) for k in range(w.prepare_page.kind.count())])
            for level in ("series", "plate", "object"):
                w.prepare_page.show_level(level)
            for page in range(w.stack.count()):
                w.show_page(page)
                app.processEvents()
            w.show_page(1)
            end = time.time() + 20
            while w.ws.busy and time.time() < end:
                app.processEvents()
            seen = []
            with mock.patch.object(GenerateDialog, "exec", lambda d: seen.append(d.windowTitle())):
                w.sequence_page.generate_gcode()
            from ui.printer_dialog import PrinterDialog
            with mock.patch.object(PrinterDialog, "exec", lambda d: (d.save(), seen.append(d.error.text()))):
                w.prepare_page.new_printer()
            self.assertEqual(seen.pop(), "Remplissez chaque ligne")
            from ui.materials_dialog import MaterialsDialog

            def library(d):
                for k in range(d.list.count()):
                    d.list.setCurrentRow(k)
                d._fill("Generic PC")
                self.assertEqual(d.title.text(), "PC générique")
                d.save()
                self.assertEqual(d.error.text(), "Donnez un nom à votre matériau")
                d.name.setText("Qqfil")
                d.fields["nozzle_temperature"].setText("9000")
                self.assertFalse(d.save())
                d.fields["nozzle_temperature"].setText("265")
                d.use()
                self.assertIsNone(d.chosen)         # changed values are not lost
                self.assertTrue(d.save())
                d.use()
            with mock.patch.object(MaterialsDialog, "exec", library):
                w.prepare_page.material_library()
            self.assertEqual(w.ws.project.config["filament"]["nozzle_temperature"], 265)
            self.assertEqual(w.ws.project.presets["filament"], "Qqfil")
            w.ws.set_preset("filament", "Generic PLA")
            w.go(w.transition_page)
            with mock.patch.object(EjectDialog, "exec", lambda d: seen.append(d.windowTitle())):
                w.eject_assistant()
            with mock.patch.object(FillDialog, "exec", lambda d: seen.append(d.windowTitle())):
                w.fill_plate()
            self.assertEqual(seen, ["Générer le G-code", "Assistant d'éjection", "Le plus rapide pour une quantité"])
            from ui.lab_page import BarsDialog, PartTestDialog

            def bars(d):
                d.name.setText("Qqm")
                d.checks["infill"].setChecked(True)
                d.checks["tension_XZ"].setChecked(True)
                d.size_choice._buttons["standard"].click()
                d.copies.setValue(3)
                d.result_key = "add"
            with mock.patch.object(BarsDialog, "exec", bars):
                w.lab_page.new_bars()
            import lab
            lab.add_print("Qq.gcode", 1, "Qq", 4, [1, 2], [{"name": "Qq", "count": 2, "filament": "Generic PLA", "settings": lab.conditions(w.ws.project.plate_config(w.ws.plate))}])
            w.go(w.lab_page)
            for r in range(3):
                w.lab_page.table.item(r, 6).setText("1000")
            w.lab_page.view._buttons["history"].click()
            with mock.patch.object(PartTestDialog, "exec", lambda d: seen.append(d.windowTitle())):
                w.lab_page.add_test()
            self.assertEqual(seen.pop(), "Essai d'une pièce")
            self.assertIn("Traction, à plat", {q.name for q in w.ws.project.plates})
            from ui import planning_page
            sheet = w.planning_page.build_sheet()
            with mock.patch.object(planning_page, "write_pdf") as pdf, \
                    mock.patch.object(planning_page.QFileDialog, "getSaveFileName", return_value=(str(folder / "s.pdf"), "")):
                w.planning_page.export("pdf")
                html = pdf.call_args[0][0]
            self.assertIsNotNone(sheet)
            self.assertIn("Fiche de production", html)
            self.benches(app, w)
            self.plans(app, w, folder)
            self.simple_and_shared(app, w, folder)
            w.ws._saved = w.ws._state()[0]
            w.close()
        known = set(i18n._exact.values()) | {"printer.local", "s.pdf", "Cura", "PrusaSlicer", "OrcaSlicer / Bambu Studio", "CeleauTech"}
        missing = {t for t in missing if t.strip() not in known and t.strip() not in i18n._exact}
        noise = re.compile(r"Qq|^\d|https?:|\.txt$|^[a-z_]+$|tmp|^; |^[a-z_]+\n|\n[a-z_]+$|gmail|^v\d|Antoine|PolyForm|CeleauSlicer\s|^(Position|Rotation) [XYZ]$|Settings →|settings →|Settings.*→|^\w+\. \d+ |^Filament \d|^Couleur du filament \d|^Filament profile$|^Favoris : ")
        self.assertEqual(sorted(t for t in missing if not noise.search(t)), [])


if __name__ == "__main__":
    unittest.main()
