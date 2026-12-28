"""The interface, driven off screen from the import of a model to the series file."""
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]

try:
    from PySide6.QtWidgets import QFileDialog
except ImportError:
    raise unittest.SkipTest("PySide6 not installed") from None

import cli  # noqa: E402
from printers import Link  # noqa: E402
import sequencer  # noqa: E402
import settings  # noqa: E402
import shapes  # noqa: E402
from slicer import mesh_io  # noqa: E402
from slicer.project import Project  # noqa: E402
from ui import dialogs  # noqa: E402
import extras  # noqa: E402

extras.DEFAULT = True           # every plugin is on


class Interface(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls._tmp.name)
        cls._env = {k: os.environ.get(k) for k in ("XDG_CONFIG_HOME", "APPDATA", "HOME")}
        for k in cls._env:
            os.environ[k] = str(cls.dir / "config")
        mesh_io.write_stl(cls.dir / "Bracket.stl", shapes.box(30, 20, 4))
        mesh_io.write_stl(cls.dir / "Pin.stl", shapes.cylinder(4, 10))
        import settings
        from slicer import profiles
        profiles.save("printer", "Bench", profiles.printer("klipper", "direct", bed_x=220, bed_y=220, bed_z=250, nozzle_diameter=0.4))
        settings.save_transition("G91\nG1 Z15 F600\nG90\nPAUSE\nG92 E0")
        from gui import create_app
        cls.app, cls.first = create_app(["test"])

    @classmethod
    def tearDownClass(cls):
        cls.first.ws._saved = cls.first.ws._state()[0]
        cls.first.close()
        for k, v in cls._env.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        cls._tmp.cleanup()

    def setUp(self):
        self.w = self.first
        self.w.show()
        self.w.ws._saved = self.w.ws._state()[0]
        self.w.new()
        self.ws = self.w.ws
        self.asked = []
        self._patches = [mock.patch.object(dialogs, "ask", self._ask), mock.patch.object(dialogs, "error", self._error)]
        self.answer = "cancel"
        for p in self._patches:
            p.start()

    def tearDown(self):
        for p in self._patches:
            p.stop()

    def _ask(self, _parent, title, text, *_a, **_k):
        self.asked.append((title, text))
        return self.answer

    def _error(self, _parent, title, text):
        self.asked.append((title, text))

    def wait(self):
        end = time.time() + 30
        while self.ws.busy and time.time() < end:
            self.app.processEvents()
        self.app.processEvents()
        self.assertFalse(self.ws.busy)

    def build(self):
        self.w.prepare_page.add_files([self.dir / "Bracket.stl"])
        self.ws.add_plate()
        self.w.prepare_page.add_files([self.dir / "Pin.stl"])
        self.ws.plate.count = 3
        self.ws.commit()

    def test_slice_then_preview(self):
        self.w.prepare_page.add_files([self.dir / "Bracket.stl"])
        self.assertEqual(self.ws.plate.name, "Bracket")      # named after its model
        self.w.slice_current()
        self.wait()
        self.assertIs(self.w.stack.currentWidget(), self.w.preview_page)
        self.assertEqual(len(self.w.preview_page.view.layers), 20)
        self.w.preview_page.slider.set_values(3, 9)
        self.assertEqual(self.w.preview_page.view.range, (3, 9))
        for i in range(self.w.preview_page.mode.count()):
            self.w.preview_page.mode.setCurrentIndex(i)
            self.w.preview_page._mode()

    def test_series_slices_what_is_missing_and_follows_the_edits(self):
        self.build()
        self.w.show_page(2)
        page = self.w.sequence_page
        self.assertIs(self.w.stack.currentWidget(), page)
        self.assertEqual([(p.name, n) for p, n in page.table.rows()], [("Bracket.gcode", 1), ("Pin.gcode", 3)])
        self.assertEqual(page.compat, [])
        page.cycles.setValue(5)
        rows = page.table.rows()[::-1]
        page.table.set_rows(rows, page.loaded.metas)
        page._on_table_changed()
        self.assertEqual([p.name for p in self.ws.project.plates], ["Pin", "Bracket"])
        self.assertEqual(self.ws.project.cycles, 5)
        self.w.show_page(3)
        self.assertIsNotNone(self.w.schedule_for())
        text = sequencer.compose(page.series_plan(), "; EJECT {PART_HEIGHT}")
        self.assertEqual((text.count("; EJECT 10"), text.count("; EJECT 4")), (15, 5))
        # A setting changed afterwards: only the way back slices again.
        self.ws.set_value("series", "wall_count", 4)
        self.assertEqual(len(self.ws.outdated()), 2)
        self.w.show_page(0)
        self.w.show_page(2)
        self.assertEqual(self.ws.outdated(), [])

    def test_a_long_dialog_scrolls_on_a_small_screen(self):
        from ui.printer_dialog import PrinterDialog
        for room, scrolls in ((680, True), (2000, False)):
            with mock.patch.object(PrinterDialog, "_room", lambda _d, r=room: r):
                d = PrinterDialog(self.w)
                d.show()
                self.app.processEvents()
                self.assertEqual(d._scroll is not None, scrolls)
                self.assertLessEqual(d.height(), room)
                save = d.buttons.itemAt(d.buttons.count() - 1).widget()
                self.assertLessEqual(save.mapTo(d, save.rect().bottomRight()).y(), d.height())
                d.name.setText("Small")                       # still the same fields
                self.assertEqual(d.name.window(), d)
                d.close()

    def test_the_series_is_an_option(self):
        w = self.w
        pages = [w.sidebar.buttons[w.stack.indexOf(p)] for p in w.series_pages]
        self.ws.set_value("series", "eject_enable", False)
        w.set_series(False)
        self.assertTrue(all(b.isHidden() for b in pages))
        self.w.prepare_page.add_files([self.dir / "Bracket.stl"])
        self.assertTrue(w.preview_page.series_btn.isHidden())
        self.assertFalse(w.preview_page.print_btn.isHidden())
        card = w.prepare_page.plates.cards[0]
        self.assertTrue(card.count.isHidden())
        w.slice_current()
        self.wait()
        w.preview_page.print_btn.click()                     # one plate, straight to the printer
        self.assertIs(w.stack.currentWidget(), w.printer_page)
        self.assertEqual(w.printer_page.file.read_text(encoding="utf-8"), self.ws.plate.gcode)
        self.assertTrue(all(b.isHidden() for b in pages))
        self.ws.set_value("series", "eject_enable", True)      # this printer takes its parts off: the pages come back
        self.assertFalse(any(b.isHidden() for b in pages))
        w.show_page(2)
        self.assertTrue(w.settings_page.series.isChecked())    # a transition was already saved on this computer
        w.settings_page.series.switch.setChecked(False)
        self.assertFalse(settings.load_options()["series_mode"])
        self.assertIs(w.stack.currentWidget(), w.prepare_page)
        self.ws.commit()
        self.assertTrue(pages[0].isHidden())                   # turned off by hand: stays so
        w.settings_page.series.switch.setChecked(True)
        self.assertFalse(any(b.isHidden() for b in pages))
        self.assertTrue(settings.load_options()["series_mode"])
        self.ws.set_value("series", "eject_enable", False)

    def test_save_and_reopen(self):
        self.build()
        self.ws.set_value("plate", "infill_density", 35)
        self.ws.select({(self.ws.plate.items[0].id, 0)})
        self.ws.set_value("object", "wall_count", 6)
        self.w.show_page(2)
        self.assertTrue(self.ws.is_dirty())
        with mock.patch.object(QFileDialog, "getSaveFileName", return_value=(str(self.dir / "job"), "")):
            self.assertTrue(self.w.save())
        self.assertFalse(self.ws.is_dirty())
        before = self.ws.project.to_json()
        self.w.new()
        self.assertEqual(self.ws.plate.items, [])
        self.assertTrue(self.w.open_series(self.dir / "job.celeau"))
        self.assertEqual(self.ws.project.to_json(), before)
        self.assertFalse(self.ws.is_dirty())
        self.assertEqual(self.ws.outdated(), [])
        self.w.show_page(1)
        self.assertGreater(len(self.w.preview_page.view.moves), 100)     # read back from the stored G-code
        self.assertEqual(self.asked, [])

    def test_undo_redo(self):
        self.w.prepare_page.add_files([self.dir / "Bracket.stl"])
        item = self.ws.plate.items[0]
        self.ws.set_copies(item, 4)
        self.ws.undo()
        self.assertEqual(len(self.ws.plate.items[0].copies), 1)
        self.ws.redo()
        self.assertEqual(len(self.ws.plate.items[0].copies), 4)
        self.ws.undo()
        self.ws.undo()
        self.assertEqual(self.ws.plate.items, [])

    def test_levels_of_settings(self):
        self.build()
        pin = self.ws.plate.items[0]
        self.ws.select({(pin.id, 0)})
        self.ws.set_value("plate", "wall_count", 4)
        self.assertEqual(self.ws.value("object", "wall_count"), (4, False))
        self.ws.set_value("object", "wall_count", 5)
        self.assertEqual(self.ws.project.item_config(self.ws.plate, pin)["wall_count"], 5)
        self.assertEqual(self.ws.project.plate_config(self.ws.project.plates[0])["wall_count"], 3)
        self.ws.reset_value("object", "wall_count")
        self.assertEqual(self.ws.value("object", "wall_count"), (4, False))

    def test_fields_reject_bad_values(self):
        panel = self.w.prepare_page.editors["series:process"]
        said = []
        panel.invalid.connect(said.append)
        box = panel.rows["layer_height"][2]
        for text, ok in (("abc", False), ("99", False), ("0,24", True)):
            box.setText(text)
            panel._text_edited("layer_height")
            self.assertEqual(bool(said), not ok, text)
            said.clear()
        self.assertEqual(self.ws.project.config["process"]["layer_height"], 0.24)
        width = panel.rows["outer_wall_width"][2]
        self.assertEqual(width.text(), "auto")

    def test_transform_fields(self):
        page = self.w.prepare_page
        page.add_files([self.dir / "Bracket.stl"])
        item = self.ws.plate.items[0]
        for kind, axis, text in (("size", 0, "60"), ("rot", 2, "90"), ("pos", 0, "50")):
            f = page.fields[kind, axis]
            f.setText(text)
            f.setModified(True)
            page._transform_edited(kind, axis)
        self.assertEqual([round(v, 2) for v in self.ws.project.size(item)], [40, 60, 8])
        self.assertEqual(item.copies[0][0], 50)

    def test_problems_are_announced_before_slicing(self):
        self.w.prepare_page.add_files([self.dir / "Bracket.stl"])
        self.ws.plate.items[0].copies = [[0, 0]]
        self.ws.commit()
        self.w.slice_current()
        self.assertIn("outside the bed", self.asked[0][1])
        self.assertFalse(self.ws.busy)
        self.w.show_page(2)
        self.assertIs(self.w.stack.currentWidget(), self.w.prepare_page)

    def test_import_of_foreign_gcode(self):
        folder = self.dir / "foreign"
        folder.mkdir()
        (folder / "x.gcode").write_text("G28\nG90\nM83\n; BODYSTART\n;TYPE:Perimeter\nG1 X10 Y10 Z0.2 F600\nG1 X20 E1\n; BODYEND\nM84\n")
        (folder / "serie.csv").write_text("Cycles,2\nRank,Filename,Occurrences\n1,x.gcode,7\n")
        self.assertTrue(self.w.import_folder(folder))
        self.assertEqual([(p.name, p.count, p.external) for p in self.ws.project.plates], [("x", 7, True)])
        self.assertEqual(self.ws.project.cycles, 2)
        self.ws.save(self.dir / "f.celeau")
        self.assertIn("G1 X20 E1", Project.load(self.dir / "f.celeau").plates[0].gcode)

    def test_cut_and_pause(self):
        self.w.prepare_page.add_files([self.dir / "Pin.stl"])
        self.assertFalse(self.ws.cut(self.ws.plate.items[0], 50))
        self.assertTrue(self.ws.cut(self.ws.plate.items[0], 4))
        self.assertEqual([round(float(self.ws.project.size(i)[2]), 2) for i in self.ws.plate.items], [4, 6])
        self.assertEqual(self.ws.project.problems(self.ws.plate), [])
        self.ws.set_pause(8, "PAUSE")
        self.w.slice_current()
        self.wait()
        self.assertEqual(self.ws.plate.gcode.split(";LAYER_CHANGE")[8].count("PAUSE"), 1)
        self.assertIn("Layer 8: PAUSE", self.w.preview_page.facts.text())
        self.assertIn("; thumbnail begin 300x300 ", self.ws.plate.gcode)
        page = self.w.preview_page                     # inside a layer: where the slider of the moves is
        page.slider.set_values(0, 9)
        page._layers(0, 9)
        self.assertIsNone(page._here())
        page.moves.setValue(5)
        self.assertEqual(page._here()[:2], [10, 4])
        self.ws.set_stop(page._here(), "M600")
        self.w.slice_current()
        self.wait()
        self.assertEqual(self.ws.plate.gcode.split(";LAYER_CHANGE")[10].count("M600"), 1)
        self.assertIn("In layer 10: M600", page.facts.text())
        self.ws.set_stop([10, 4], None)
        self.assertEqual(self.ws.plate.stops, [])

    def test_volumes(self):
        self.w.prepare_page.add_files([self.dir / "Bracket.stl"])
        for shape in ("cube", "cylinder", "sphere"):
            self.w.prepare_page.add_volume(shape, "negative")
        page = self.w.prepare_page
        f = page.fields["pos", 2]
        f.setText("1.5")
        f.setModified(True)
        page._transform_edited("pos", 2)
        self.assertEqual(self.ws.plate.items[-1].z, 1.5)
        # The volume follows its part: moved by hand, then by the arrangement.
        part, vol = self.ws.plate.items[0], self.ws.plate.items[-1]

        def gap():
            return [round(a - b, 2) for a, b in zip(vol.copies[0], part.copies[0])]
        before = gap()
        self.ws.select({(part.id, 0)})
        page._moved(12, -7, True)
        self.assertEqual(gap(), before)
        self.ws.set_copies(part, 5)
        self.assertEqual(gap(), before)
        self.ws.set_copies(part, 1)
        self.assertEqual(self.ws.project.problems(self.ws.plate), [])
        self.w.slice_current()
        self.wait()
        self.assertEqual(self.w.ws.result(self.ws.plate).damaged, [])

    def test_support_brush(self):
        page = self.w.prepare_page
        page.add_files([self.dir / "Bracket.stl"])
        page.tool["paint"].click()
        self.assertTrue(page.view.painting)
        item = self.ws.plate.items[0]
        for x in (-5, 0, 5):
            page._paint(item.id, [x, 0, 4], False)
        self.ws.commit()
        self.assertEqual([d[0] for d in item.paint], [3, 3, 3])
        self.ws.undo()                           # the whole stroke at once
        self.assertEqual(self.ws.plate.items[0].paint, [])
        self.ws.redo()
        self.assertEqual(len(self.ws.plate.items[0].paint), 3)
        page._clear_paint()
        self.assertEqual(self.ws.plate.items[0].paint, [])
        page._escape()
        self.assertFalse(page.view.painting)

    def test_recovery(self):
        self.w.prepare_page.add_files([self.dir / "Pin.stl"])
        self.w.autosave()
        self.ws._saved = self.ws._state()[0]
        self.w.new()
        self.answer = "open"
        self.w.offer_recovery()
        self.assertEqual([i.name for i in self.ws.plate.items], ["Pin"])
        self.assertTrue(self.ws.is_dirty())
        self.assertIsNone(self.ws.path)
        self.assertFalse(self.w._recovery.exists())

    def test_cancel(self):
        mesh_io.write_stl(self.dir / "Big.stl", shapes.sphere(60, 200))
        self.w.prepare_page.add_files([self.dir / "Big.stl"])
        self.w.slice_current()
        self.assertTrue(self.ws.busy)
        self.ws.cancel()
        self.assertFalse(self.ws.busy)
        self.assertIsNone(self.ws.plate.gcode)

    def test_unsaved_changes(self):
        self.w.prepare_page.add_files([self.dir / "Pin.stl"])
        self.w.new()
        self.assertEqual(self.asked[0][0], "Save the series?")
        self.assertEqual(len(self.ws.plate.items), 1)

    def test_command_line(self):
        out = self.dir / "c.celeau"
        base = ["slice", str(self.dir / "Pin.stl"), "-o", str(out), "--copies", "4", "--set", "infill_density=30"]
        self.assertEqual(cli.run(base), 0)
        self.assertEqual(cli.run(base), 3)
        self.assertEqual(cli.run([*base, "--overwrite", "--set", "infill_density=300"]), 1)
        p = Project.load(out)
        p.cycles, p.transition = 3, {"name": "T", "gcode": "G1 Z30 F600\n; OUT {PART_INDEX}", "duration_s": None}
        p.save(out)
        self.assertEqual(cli.run(["build", str(out), "-o", str(self.dir / "c.gcode")]), 0)
        self.assertEqual((self.dir / "c.gcode").read_text().count("; OUT"), 3)

    def test_menu_of_the_plates(self):
        """Clicked for real: an entry tied to the wrong thing only fails there."""
        from PySide6.QtWidgets import QMenu
        got, plates = [], self.w.prepare_page.plates
        plates.rename.connect(lambda: got.append("rename"))
        plates.fill.connect(lambda: got.append("fill"))
        actions = {a.text().rstrip("…"): a for m in plates.findChildren(QMenu) for a in m.actions()}
        with mock.patch.object(dialogs.Dialog, "exec", lambda dlg: None):
            for text in ("Rename", "Fastest way to make a quantity"):
                actions[text].trigger()
        self.assertEqual(got, ["rename", "fill"])

    def test_fill_the_plate(self):
        from ui.fill_dialog import FillDialog
        self.w.prepare_page.add_files([self.dir / "Pin.stl"])

        def run(dlg):
            dlg.wanted.setValue(6)
            dlg.compare()
            end = time.time() + 60
            while dlg._task is not None and time.time() < end:
                self.app.processEvents()
            self.assertGreaterEqual(len(dlg.choices), 5)
            dlg.table.selectRow([c.copies for c in dlg.choices].index(3))
            dlg.result_key = "apply"
        with mock.patch.object(FillDialog, "exec", run):
            self.w.fill_plate()
        self.assertEqual((len(self.ws.plate.items[0].copies), self.ws.plate.count), (3, 2))
        self.assertEqual(self.ws.project.problems(self.ws.plate), [])
        self.ws.add_plate()
        self.w.fill_plate()
        self.assertIn("single model", self.asked[-1][1])

    def test_ejection_assistant(self):
        from slicer import eject
        from ui.eject_dialog import EjectDialog

        def run(dlg):
            dlg.panel.edited.emit("belt_stepper", "tapis")
            self.assertIn("STEPPER=tapis", dlg.text.toPlainText())
            dlg.result_key = "use"
        with mock.patch.object(EjectDialog, "exec", run):
            self.w.eject_assistant()
        self.addCleanup(self.w.transition_page.use_block, "By hand", "G91\nG1 Z15 F600\nG90\nPAUSE\nG92 E0")
        self.assertEqual(self.ws.project.transition["gcode"], eject.TRANSITION)
        self.assertTrue(self.ws.project.config["printer"]["eject_enable"])
        self.assertEqual(self.w._eject_risks(), [])
        self.ws.set_value("series", "eject_enable", False)                  # as in the next series, when the profile was not saved
        self.assertEqual([r.title for r in self.w._eject_risks()], ["The transition ejects the parts, but the printer does not say it"])

    def test_camera(self):
        import test_series_tools as t
        from PySide6.QtCore import QBuffer, QByteArray
        from PySide6.QtGui import QColor, QImage
        image = QImage(64, 48, QImage.Format.Format_RGB32)
        image.fill(QColor("red"))
        data = QByteArray()
        buffer = QBuffer(data)
        buffer.open(QBuffer.OpenModeFlag.WriteOnly)
        image.save(buffer, "JPG")
        page = self.w.printer_page

        def wait(ready):
            end = time.time() + 10
            while not ready() and time.time() < end:
                self.app.processEvents()
            self.assertTrue(ready())
        with t.fake_printer() as server, mock.patch.object(t, "PICTURE", bytes(data)):
            self.w.show()
            self.w.go(page)
            page.set_link(Link("1", "moonraker", "Mine", f"127.0.0.1:{server.server_address[1]}", "secret"))
            page.connect_printer()
            wait(lambda: not page.camera_card.isHidden())
            self.assertIn("declared", page.camera_text.text())
            page.disconnect_printer()
            self.assertTrue(page.camera_card.isHidden())
            server.webcams = [{"name": "bed", "enabled": True, "rotation": 90, "snapshot_url": "/webcam/?action=snapshot"}]
            page.connect_printer()
            wait(lambda: page.picture.image is not None)
            self.assertEqual((page.picture.image.width(), page.picture.image.height()), (48, 64))
            self.w.go(self.w.transition_page)
            wait(lambda: not page._filming)
            self.app.processEvents()
            page.film()
            self.assertFalse(page._filming)         # nothing is asked while the page is hidden
            page.disconnect_printer()

    def test_print_again_from_the_printer(self):
        from test_series_tools import fake_printer
        from ui.generate_dialog import GenerateDialog
        self.build()
        page = self.w.printer_page
        self.w.show_page(2)

        def whole(dlg):
            dlg.pause.setValue(2)
            dlg.parts.setText("9-")
            self.assertFalse(dlg._ok.isEnabled())
            dlg.parts.setText("")
            self.assertTrue(dlg._ok.isEnabled())
            dlg.result_key = "generate"

        def rest(dlg):
            self.assertEqual(dlg.parts.text(), "3-4")
            dlg.result_key = "generate"
        out = self.dir / "all.gcode"
        with mock.patch.object(GenerateDialog, "exec", whole), mock.patch.object(QFileDialog, "getSaveFileName", return_value=(str(out), "")):
            self.w.sequence_page.generate_gcode()
        self.assertEqual(self.ws.project.pause_every, 2)
        self.assertEqual(page.file, out)
        import jobs
        job = jobs.find("all.gcode")
        self.assertEqual(job.numbers, [1, 2, 3, 4])
        status = {"print_stats": {"state": "printing", "filename": "all.gcode", "print_duration": 60.0},
                  "virtual_sdcard": {"file_position": job.ends[1] + 10, "file_size": job.size, "progress": 0.5},
                  "extruder": {"temperature": 210.2, "target": 210}, "heater_bed": {"temperature": 60, "target": 60}}

        def until(test):
            end = time.time() + 10
            while not test() and time.time() < end:
                self.app.processEvents()
            self.assertTrue(test())
        with fake_printer(status) as server:
            page.set_link(Link("1", "moonraker", "Mine", f"127.0.0.1:{server.server_port}", "secret"))
            page.connect_printer()
            until(lambda: page.ready)
            self.assertEqual(page.part_tile.value.text(), "3/4")
            self.assertFalse(page.print_btn.isEnabled())            # never over a running print
            self.answer = "stop"
            page.cancel()
            until(lambda: any(c[0].endswith("/cancel") for c in server.calls))
            status["print_stats"]["state"] = "cancelled"
            until(lambda: not page.now.waiting)
            page.poll()
            until(lambda: page.left.text() == "3-4")
            self.answer = "cancel"
            page.send(True)                                          # not confirmed: nothing leaves
            self.assertFalse(any("upload" in c[0] for c in server.calls))
            self.answer = "start"
            page.send(True)
            until(lambda: page.now.sending is None)
            self.assertTrue(any("print/start" in c[0] for c in server.calls))
            page.disconnect_printer()
            until(lambda: not page.now._tasks)
        part = self.dir / "rest.gcode"
        self.answer = "done"
        with mock.patch.object(GenerateDialog, "exec", rest), mock.patch.object(QFileDialog, "getSaveFileName", return_value=(str(part), "")):
            page.again_btn.click()
        self.assertEqual(jobs.find("rest.gcode").numbers, [3, 4])

    def test_engineer_mode(self):
        import lab
        from ui.lab_page import BarsDialog, PartTestDialog
        from ui.generate_dialog import GenerateDialog
        page = self.w.lab_page

        def bars(dlg):
            dlg.name.setText("PLA test")
            dlg.copies.setValue(3)
            for k, box in dlg.checks.items():
                box.setChecked(k in ("tension_XY", "bending_XY"))
            self.assertIn("6 bars", dlg.summary.text())
            dlg.result_key = "add"
        with mock.patch.object(BarsDialog, "exec", bars):
            page.new_bars()
        self.assertEqual([q.name for q in self.ws.project.plates], ["Tension, flat", "Bending, flat"])
        self.w.go(page)
        for r, text in enumerate(("1000", "1020 N", "980")):
            page.table.item(r, 6).setText(text)
        self.assertEqual(page.table.item(0, 7).text(), "50.0")
        self.assertIn("MPa", page.flat_tile.value.text())
        page.table.item(0, 6).setText("abc")                          # refused, the old value stays
        self.assertEqual(page.table.item(0, 6).text(), "1000.0")
        (self.dir / "one.csv").write_text("Force;Deflection\n0;0\n" + "".join(f"{k};{k / 50}\n" for k in range(1, 90)))
        page.table.setCurrentCell(3, 0)
        page.load_files([self.dir / "one.csv"])
        self.assertEqual(page.table.item(3, 6).text(), "89.0")
        self.assertTrue(page.table.item(3, 8).text())
        page.table.item(0, 9).setCheckState(page.table.item(0, 9).checkState().Unchecked)
        self.assertEqual(page.summary.item(0, 3).text(), "2/3")

        out = self.dir / "bars.gcode"
        self.w.show_page(2)
        with mock.patch.object(GenerateDialog, "exec", lambda d: setattr(d, "result_key", "generate")), \
                mock.patch.object(QFileDialog, "getSaveFileName", return_value=(str(out), "")):
            self.w.sequence_page.generate_gcode()
        self.w.go(page)
        self.assertEqual(page.record()["file"], "bars.gcode")
        self.assertEqual(page.record()["plates"][0]["settings"]["infill_density"], 100.0)     # the bars, not the profile

        def tested(dlg):
            dlg.fields["number"].setText("7")
            dlg.fields["force"].setText("8.5 kg")
            dlg._add()
            self.assertIsNone(dlg.result_key)                         # there is no part 7
            dlg.fields["number"].setText("2")
            dlg._add()
        with mock.patch.object(PartTestDialog, "exec", tested):
            page.add_test()
        self.assertEqual(page.test_table.item(0, 2).text(), "83.4")
        self.w.printer_page.ended.emit("bars.gcode", out.stat().st_size, "complete", 2)
        self.assertEqual(lab.prints()[0]["state"], "complete")
        with mock.patch.object(QFileDialog, "getSaveFileName", return_value=(str(self.dir / "m.csv"), "")):
            page.export()
        self.assertIn("PLA test", (self.dir / "m.csv").read_text(encoding="utf-8-sig"))
        self.answer = "delete"
        page.delete_material()
        self.assertIsNone(page.material())
        self.w.settings_page.set_level("complete")

    # ------------------------------------------------------------ simple mode, settings as a whole, profiles in a file
    def measured(self):
        """Waits until the simple mode has looked at every part."""
        simple = self.w.prepare_page.simple
        simple.update_all()
        end = time.time() + 30
        while (simple._task is not None or simple._timer.isActive()) and time.time() < end:
            self.app.processEvents()
        self.assertIsNone(simple._task)

    def test_simple_mode(self):
        page = self.w.prepare_page
        self.w.settings_page.set_level("simple")
        self.addCleanup(self.w.settings_page.set_level, "complete")
        self.assertTrue(page.simple.isVisible())
        self.assertFalse(page.stack.isVisible() or page.levels.isVisible() or page.import_btn.isVisible())
        page.add_files([self.dir / "Bracket.stl", self.dir / "Pin.stl"])
        self.measured()
        a, b = self.ws.plate.items
        self.assertEqual([i.use for i in (a, b)], ["daily", "daily"])                    # a new part has a use at once
        self.assertEqual(a.overrides["wall_count"], 3)
        self.ws.select({(b.id, 0)})
        page.simple.cards["strong"].click()
        self.measured()
        self.assertEqual((a.use, b.use), ("daily", "strong"))                            # each part has its own
        self.assertGreater(b.overrides["wall_count"], a.overrides["wall_count"])
        self.assertTrue(page.simple.cards["strong"].isChecked())
        self.ws.undo()
        self.measured()
        self.assertEqual([i.use for i in self.ws.plate.items], ["daily", "daily"])       # the use and its settings, at once
        self.ws.redo()
        self.measured()
        self.ws.select(set())
        self.w.slice_current()
        self.wait()
        self.assertTrue(self.ws.project.is_current(self.ws.plate))
        self.w.show_page(0)
        series = dict(self.ws.project.config["process"])
        self.w.settings_page.set_level("complete")                                       # nothing is lost, nothing is locked
        self.assertTrue(page.stack.isVisible())
        b = self.ws.plate.items[1]
        self.ws.select({(b.id, 0)})
        page.show_level("object")
        page._edit("object", "wall_count", 9)
        self.assertEqual(self.ws.project.config["process"], series)
        self.w.settings_page.set_level("simple")
        self.measured()
        self.assertEqual(b.overrides["wall_count"], 9)                                   # set by hand: kept until a use is chosen again
        self.assertIn("changed by hand", page.simple.list.item(1).text())
        page.simple.cards["strong"].click()
        self.measured()
        self.assertEqual(b.overrides["wall_count"], 5)

    def test_simple_mode_leaves_an_opened_series_alone(self):
        self.w.prepare_page.add_files([self.dir / "Bracket.stl"])
        self.ws.plate.items[0].overrides["wall_count"] = 7
        self.ws.commit()
        self.w.settings_page.set_level("simple")
        self.addCleanup(self.w.settings_page.set_level, "complete")
        self.measured()
        item = self.ws.plate.items[0]
        self.assertEqual((item.use, item.overrides), ("", {"wall_count": 7}))
        self.w.prepare_page.simple.cards["draft"].click()
        self.measured()
        self.assertEqual((item.use, item.overrides["wall_count"]), ("draft", 2))

    def test_the_material_changes_what_was_decided(self):
        self.w.settings_page.set_level("simple")
        self.addCleanup(self.w.settings_page.set_level, "complete")
        self.w.prepare_page.add_files([self.dir / "Bracket.stl"])
        self.measured()
        before = self.ws.plate.items[0].overrides["outer_wall_speed"]
        self.ws.set_preset("filament", "Generic TPU")
        self.measured()
        self.assertLess(self.ws.plate.items[0].overrides["outer_wall_speed"], before)
        self.ws.set_preset("filament", "Generic PLA")

    def test_copy_paste_and_give_the_settings(self):
        from PySide6.QtWidgets import QApplication
        from slicer import profiles
        page = self.w.prepare_page
        page.add_files([self.dir / "Bracket.stl", self.dir / "Pin.stl"])
        self.ws.add_plate("Two")
        page.add_files([self.dir / "Pin.stl"])
        self.ws.set_current(0)
        a, b = self.ws.plate.items
        bar = page.bars["object"]
        said = []
        bar.message.connect(said.append)
        self.addCleanup(bar.message.disconnect, said.append)
        bar.copy()
        self.assertEqual(said[-1], "Select an object first")
        self.ws.select({(a.id, 0)})
        page._edit("object", "wall_count", 6)
        page._edit("object", "layer_height", 0.12)
        bar.copy()
        self.ws.select({(b.id, 0)})
        page._edit("object", "infill_density", 77)
        bar.paste()
        self.assertEqual(b.overrides, {"wall_count": 6, "layer_height": 0.12})
        self.ws.undo()
        self.assertEqual(self.ws.plate.items[1].overrides, {"infill_density": 77})
        QApplication.clipboard().setText("hello")
        bar.paste()
        self.assertIn("No settings to paste", said[-1])
        self.ws.select({(self.ws.plate.items[0].id, 0)})
        bar._spread(False)
        self.assertEqual([i.overrides.get("wall_count") for p in self.ws.project.plates for i in p.items], [6, 6, None])
        bar._spread(True)
        self.assertEqual([i.overrides.get("wall_count") for p in self.ws.project.plates for i in p.items], [6, 6, 6])
        with mock.patch("ui.transition_page.ask_name", return_value="Fine & strong"):
            bar.save()
        self.assertEqual(profiles.get("object", "Fine & strong"), {"wall_count": 6, "layer_height": 0.12})
        bar._fill_profiles()
        self.assertIn("Fine && strong", [x.text() for x in bar.profiles_menu.actions()])
        plate = page.bars["plate"]                                                      # an object profile also suits a plate
        self.ws.select(set())
        plate.use("Fine & strong")
        self.assertEqual(self.ws.plate.overrides["wall_count"], 6)
        plate._promote()
        self.assertEqual((self.ws.plate.overrides, self.ws.project.config["process"]["wall_count"]), ({}, 6))
        self.answer = "delete"
        bar.delete("Fine & strong")
        self.assertNotIn("Fine & strong", profiles.names("object"))

    def test_profiles_go_out_and_come_back(self):
        import share
        from slicer import profiles
        from ui.share_dialog import ExportDialog, ImportDialog
        page = self.w.prepare_page
        self.ws.project.config["filament"]["nozzle_temperature"] = 207
        one = self.dir / "one.celeauprofile"
        with mock.patch.object(QFileDialog, "getSaveFileName", return_value=(str(one), "")):
            page.export_profile("filament")
        self.assertEqual([(e.kind, e.name) for e in share.read(one)], [("filament", "Generic PLA")])
        self.ws.set_preset("filament", "Generic PLA")
        with mock.patch.object(ImportDialog, "exec", lambda d: d.take()):
            self.w.import_profiles(one)
        self.assertEqual(self.ws.project.presets["filament"], "Generic PLA (2)")         # a single one is chosen
        self.assertEqual(self.ws.project.config["filament"]["nozzle_temperature"], 207)
        everything = self.dir / "all.celeauprofile"

        def export(d):
            d.tree.tick(False)
            self.assertEqual(d.tree.chosen(), [])
            d.tree.tick(True)
            with mock.patch.object(QFileDialog, "getSaveFileName", return_value=(str(everything), "")):
                d.save()
        with mock.patch.object(ExportDialog, "exec", export):
            self.w.settings_page._export()
        self.assertIn(("printer", "Bench"), [(e.kind, e.name) for e in share.read(everything)])
        profiles.delete("filament", "Generic PLA (2)")
        self.ws.set_preset("filament", "Generic PLA")
        seen = []

        def take(d):
            seen.append([e.name for e in d.tree.chosen()])
            d.take()
        with mock.patch.object(ImportDialog, "exec", take):
            self.w.import_profiles(everything)
        self.assertEqual(seen, [["Generic PLA (2)"]])                                    # what is already here is not ticked
        self.assertIn("Generic PLA (2)", profiles.names("filament"))
        profiles.delete("filament", "Generic PLA (2)")
        (self.dir / "bad.celeauprofile").write_text("{")
        self.w.import_profiles(self.dir / "bad.celeauprofile")
        self.assertEqual(self.asked[-1][0], "Nothing imported")

    def test_command_line_without_a_printer(self):
        from slicer import profiles
        profiles.delete("printer", "Bench")
        try:
            out, model = self.dir / "np.gcode", str(self.dir / "Pin.stl")
            self.assertNotEqual(cli.run(["slice", model, "-o", str(out)]), 0)
            sizes = [w for k, v in (("bed_x", 200), ("bed_y", 200), ("bed_z", 200), ("nozzle_diameter", 0.4)) for w in ("--set", f"{k}={v}")]
            self.assertEqual(cli.run(["slice", model, "-o", str(out), "--firmware", "marlin", *sizes]), 0)
            self.assertIn("M104 S0", out.read_text())
        finally:
            profiles.save("printer", "Bench", profiles.printer("klipper", "direct", bed_x=220, bed_y=220, bed_z=250, nozzle_diameter=0.4))

    def test_first_printer(self):
        import settings
        from slicer import profiles
        from ui.printer_dialog import PrinterDialog
        profiles.delete("printer", "Bench")
        try:
            self.w.new()
            self.assertFalse(self.ws.has_printer)
            self.w.prepare_page.add_files([self.dir / "Pin.stl"])
            with mock.patch.object(PrinterDialog, "exec", lambda d: None):       # "Later"
                self.w.slice_current()
                self.assertFalse(self.w.slice_all())
            self.assertFalse(self.ws.busy)

            def describe(dlg):
                self.assertEqual((dlg.firmware.value(), dlg.drive.value()), ("", ""))   # nothing is chosen in advance
                dlg.save()
                self.assertIsNone(dlg.saved)
                dlg.name.setText("Bench")
                dlg.firmware._buttons["marlin"].click()
                dlg.drive._buttons["bowden"].click()
                for f, v in zip(dlg.fields.values(), ("300", "300", "400", "abc")):
                    f.setText(v)
                dlg.save()
                self.assertIsNone(dlg.saved)
                dlg.fields["nozzle_diameter"].setText("0,6")
                dlg.save()
            with mock.patch.object(PrinterDialog, "exec", describe):
                self.w.slice_current()
            self.wait()
            self.assertEqual(self.ws.project.config["printer"]["nozzle_diameter"], 0.6)
            self.assertIn("M104 S0", self.ws.plate.gcode)
            self.assertEqual(self.w.prepare_page.presets["printer"].currentText(), "Bench")
        finally:
            profiles.delete("printer", "Bench")
            profiles.save("printer", "Bench", profiles.printer("klipper", "direct", bed_x=220, bed_y=220, bed_z=250, nozzle_diameter=0.4))
            settings.save_last_presets({"printer": "Bench"})

    def test_unfinished_transition_blocks_a_series(self):
        import settings
        self.build()
        self.w.show_page(2)
        with mock.patch.object(self.w.sequence_page, "_get_transition", return_value=settings.DEFAULT_TRANSITION):
            self.w.sequence_page.generate_gcode()
        self.assertEqual(self.asked[-1][0], "Transition to complete")


if __name__ == "__main__":
    unittest.main()
