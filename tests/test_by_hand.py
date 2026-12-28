"""What came out of using the application by hand, on Windows, on 27 December 2026."""
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np
from extra_window import WindowCase, shapes

import settings
from slicer.project import Item, Plate


class ByHand(WindowCase):
    # ------------------------------------------------------------ words
    def test_a_text_is_translated_once(self):
        """“Queue” became “File”, then “Fichier”: the text of a button went twice through the catalogue."""
        from PySide6.QtWidgets import QCheckBox, QLabel, QPushButton

        from ui import i18n
        i18n.set_language("fr")
        self.addCleanup(i18n.set_language, "en")
        with mock.patch.dict(i18n._exact, {"Qq one": "Qq two", "Qq two": "Qq three"}):
            for cls in (QPushButton, QLabel, QCheckBox):
                w = cls("Qq one")
                self.assertEqual(w.text(), "Qq two")
                w.setText("Qq one")
                self.assertEqual(w.text(), "Qq two", cls.__name__)

    def test_the_problem_over_the_view_is_in_french(self):
        from ui import i18n
        i18n.set_language("fr")
        self.addCleanup(i18n.set_language, "en")
        for _ in range(2):
            self.w.ws.plate.items.append(Item("Tour", self.w.ws.project.add_mesh(shapes.box(20, 20, 300)), [[50.0, 50.0]]))
        self.w.ws.commit()
        self.assertTrue(self.w.prepare_page.problem.text().startswith("Tour : 300.0 mm de haut"), self.w.prepare_page.problem.text())

    # ------------------------------------------------------------ plates
    def test_names_of_new_plates(self):
        ws = self.w.ws
        ws.plate.name = "Plateau 1"
        self.assertEqual(ws._free_name("Plateau 1"), "Plateau 2")
        self.assertEqual(ws._free_name("Lid"), "Lid")
        ws.plate.name = "Screw M8"
        self.assertEqual(ws._free_name("Screw M8"), "Screw M8 2")

    def test_what_is_too_much_goes_on_other_plates(self):
        ws = self.w.ws
        a = self.add(shapes.box(150, 150, 5), "Large")
        b = self.add(shapes.box(60, 60, 5), "Small")
        ws.set_copies(b, 14)
        self.messages.clear()
        ws.arrange()
        held = [{i.name: len(i.copies) for i in p.items} for p in ws.project.plates]
        self.assertEqual(sum(h.get("Small", 0) for h in held), 14)
        self.assertEqual(held[0].get("Large"), 1)
        self.assertEqual(self.messages, [f"The plate is full: {len(held) - 1} more plate(s) made"])
        for p in ws.project.plates:
            self.assertEqual(ws.project.problems(p), [])
        self.assertEqual(ws.project.plates[0].items[0].id, a.id)
        ids = [i.id for p in ws.project.plates for i in p.items]
        self.assertEqual(len(ids), len(set(ids)))
        ws.undo()
        self.assertEqual(len(ws.project.plates), 1)

    def test_larger_than_the_bed_stays_where_it_is(self):
        ws = self.w.ws
        for size in (300, 20):
            ws.plate.items.append(Item("Part", ws.project.add_mesh(shapes.box(size, 20, 5)), [[50.0, 50.0]]))
        self.messages.clear()
        ws.arrange()
        self.assertEqual((len(ws.project.plates), self.messages), (1, ["Some objects do not fit on the bed"]))

    def test_the_pins_stay_together(self):
        """188 pins were spread around the pieces of 14 plates."""
        ws, bed = self.w.ws, 210
        whole = Item("Box", ws.project.add_mesh(shapes.box(20, 20, 20)), [[0.0, 0.0]])
        ws.plate.items = [whole]
        pieces = [Item(f"Box {k}/4", ws.project.add_mesh(shapes.box(bed - 60, bed - 60, 20 + k)), [[0.0, 0.0]]) for k in (1, 2, 3, 4)]
        pins = Item("Box dowel", ws.project.add_mesh(shapes.box(28, 10, 9)), [[0.0, 0.0] for _ in range(150)])
        self.assertEqual(ws.spread(whole, [*pieces, pins], (pins,)), len(ws.project.plates))
        names = [p.name for p in ws.project.plates]
        self.assertEqual(sorted(names[:4]), ["Box 1/4", "Box 2/4", "Box 3/4", "Box 4/4"])
        self.assertEqual(names[4:], ["Box dowel", "Box dowel 2", "Box dowel 3"][:len(names) - 4])
        self.assertEqual([len(p.items) for p in ws.project.plates], [1] * len(names))
        self.assertEqual(sum(len(i.copies) for p in ws.project.plates for i in p.items if i.name == "Box dowel"), 150)

    def test_the_plate_in_use_is_in_sight(self):
        ws, bar = self.w.ws, self.w.prepare_page.plates
        ws.add_plates([Plate(f"P{k}", items=[Item("A", ws.project.add_mesh(shapes.box(5, 5, 5)), [[50.0, 50.0]])]) for k in range(20)])
        ws.set_current(19)
        for _ in range(30):
            self.app.processEvents()
            time.sleep(0.002)
        card, area = bar.cards[19], bar.area
        x = card.mapTo(area.viewport(), card.rect().topLeft()).x()
        self.assertTrue(0 <= x <= area.viewport().width() - 60, x)

    def test_duration_of_a_plate_read_back(self):
        self.add(shapes.box(20, 20, 4))
        self.slice()
        ws = self.w.ws
        seconds = ws.duration(ws.plate)
        ws.save(self.dir / "a.celeau")
        ws.open(self.dir / "a.celeau")
        self.assertIsNone(ws.result(ws.plate))
        self.assertAlmostEqual(ws.duration(ws.plate), seconds, delta=1)

    # ------------------------------------------------------------ series
    def test_parts_of_a_plate_are_counted(self):
        self.add(shapes.box(20, 20, 4)).copies = [[50.0, 50.0], [90.0, 50.0], [130.0, 50.0]]
        self.w.ws.commit()
        self.slice()
        self.w.show_page(2)
        page = self.w.sequence_page
        page.cycles.setValue(2)
        self.assertEqual(page.parts_tile.value.text(), "6")
        self.assertEqual(page.formula.text(), "2 cycles × 1 plate = 2 plates, 6 parts")

    def test_start_follows_the_clock_until_it_is_chosen(self):
        page = self.w.planning_page
        page._offered = page.start_edit.dateTime().addSecs(-3600)
        page.start_edit.setDateTime(page._offered)
        self.w.show_page(3)
        self.assertGreater(page.start_datetime(), datetime.now() - timedelta(minutes=1))
        self.w.show_page(0)
        chosen = page.start_edit.dateTime().addSecs(-7200)
        page.start_edit.setDateTime(chosen)
        self.w.show_page(3)
        self.assertEqual(page.start_edit.dateTime(), chosen)

    # ------------------------------------------------------------ typing, files
    def test_enter_goes_to_the_next_line(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QLineEdit, QTableWidgetItem

        from ui.lab_page import _table
        t = _table(["a", "b"])
        t.setRowCount(3)
        for r in range(3):
            for c in range(2):
                t.setItem(r, c, QTableWidgetItem(""))
        self.addCleanup(t.deleteLater)
        t.show()
        t.activateWindow()
        t.setCurrentCell(0, 1)
        for text in ("1.5", "2.5", "3.5"):
            t.editItem(t.currentItem())
            editor = t.viewport().findChild(QLineEdit)
            editor.setText(text)
            QTest.keyClick(editor, Qt.Key.Key_Return)
            for _ in range(5):
                self.app.processEvents()
        self.assertEqual([t.item(r, 1).text() for r in range(3)], ["1.5", "2.5", "3.5"])
        self.assertEqual(t.currentRow(), 2)

    def test_folders_are_kept_for_each_kind_of_file(self):
        from ui import places
        models, code = self.dir / "models", self.dir / "code"
        models.mkdir()
        code.mkdir()
        stl, gcode = "Models (*.stl *.3mf)", "G-code (*.gcode *.gco)"
        places.keep([str(models / "a.stl")], stl)
        places.keep(str(code / "a.gcode"), gcode)
        self.assertEqual(places.start("", stl), str(models))
        self.assertEqual(places.start(str(Path.home() / "serie.gcode"), gcode), str(code / "serie.gcode"))
        self.assertEqual(places.start(str(models / "x.gcode"), gcode), str(models / "x.gcode"))         # asked by the program
        code.rmdir()
        self.assertEqual(places.start("", gcode), str(places.first("gcode")))
        places.keep("", gcode)                                                                        # nothing chosen
        self.assertEqual(settings.load_folders()["gcode"], str(code))

    # ------------------------------------------------------------ view
    def test_a_large_part_is_seen_whole(self):
        view = self.w.prepare_page.view
        view.resize(800, 500)
        view.objects = [("a", 0, shapes.box(600, 600, 600), 110.0, 110.0, 0.0, "part")]
        view.home()
        corners = np.array([[x, y, z, 1] for x in (-190, 410) for y in (-190, 410) for z in (0, 600)], float)
        p = corners @ view.matrix().T
        self.assertTrue((p[:, 3] > 0).all())
        self.assertTrue((abs(p[:, :2] / p[:, 3:]) <= 1).all())
        self.assertGreater(abs(p[:, :2] / p[:, 3:]).max(), 0.8)                                     # and not lost in the middle
        view.objects = [("a", 0, shapes.box(190, 190, 194), 110.0, 110.0, 0.0, "part")]                # on the bed, and tall
        view.home()
        top = np.array([[x, y, 194, 1] for x in (15, 205) for y in (15, 205)], float) @ view.matrix().T
        self.assertTrue((abs(top[:, :2] / top[:, 3:]) <= 1).all())
        view.objects = [("a", 0, shapes.box(20, 20, 20), 110.0, 110.0, 0.0, "part")]
        view.home()
        self.assertAlmostEqual(view.dist, 1.75 * 220)

    def test_a_quick_stroke_has_no_gap(self):
        from PySide6.QtCore import QPointF, Qt
        view, touched = self.w.prepare_page.view, []
        view._stroke, view._last = True, QPointF(10, 10)
        event = SimpleNamespace(buttons=lambda: Qt.MouseButton.LeftButton, position=lambda: QPointF(130, 10))
        with mock.patch.object(view, "pick", lambda pos: pos.x()), mock.patch.object(view, "_touch", lambda hit, _e: touched.append(hit)):
            view.mouseMoveEvent(event)
        view._stroke = False
        self.assertEqual(touched[-1], 130)
        self.assertLessEqual(max(np.diff([10, *touched])), 6.01)

    # ------------------------------------------------------------ warnings
    def test_text_over_a_hole(self):
        from extras import lettering
        ws = self.w.ws
        item = self.add(shapes.tube(20, 12, 8), "Ring")
        with self.assertRaisesRegex(ValueError, "nothing under it"):
            lettering.put(ws.project, ws.plate, item, "A1", lettering.Style(size=5))
        with self.assertRaisesRegex(ValueError, "nothing under it"):
            lettering.put(ws.project, ws.plate, item, "A1", lettering.Style(size=5, relief=True))
        self.assertTrue(lettering.put(ws.project, ws.plate, item, "I", lettering.Style(size=4, y=16)))
        self.assertFalse(lettering.put(ws.project, ws.plate, item, "I", lettering.Style(size=8, y=11)))

    def test_a_text_comes_with_each_copy(self):
        from extras import lettering
        ws = self.w.ws
        item = self.add(shapes.box(30, 30, 5), "Tag")
        lettering.put(ws.project, ws.plate, item, "A1", lettering.Style(size=8, x=4))
        ws.commit()
        text = ws.plate.items[1]

        def gaps():
            return sorted((round(v[0] - p[0], 2), round(v[1] - p[1], 2)) for v, p in zip(sorted(text.copies), sorted(item.copies)))
        one = gaps()
        ws.set_copies(item, 5)
        self.assertEqual((len(item.copies), len(text.copies)), (5, 5))
        self.assertEqual(gaps(), one * 5)                                                              # on each part, at the same place
        self.assertEqual(ws.project.problems(ws.plate), [])
        ws.set_copies(item, 2)
        self.assertEqual((len(text.copies), gaps()), (2, one * 2))
        ws.select({(item.id, 0)})
        ws.delete_selection()
        self.assertEqual((len(text.copies), gaps()), (1, one))
        ws.select({(item.id, 0)})
        ws.delete_selection()
        self.assertEqual(ws.plate.items, [])

    def test_the_end_of_a_long_name_is_seen(self):
        from ui import i18n
        ws, page = self.w.ws, self.w.prepare_page
        ws.plate.name = "A very long name of a plate that goes on 3/48"
        ws.plate.items.append(Item("Mark", ws.project.add_mesh(shapes.box(5, 5, 5)), [[50.0, 50.0]], kind="negative"))
        ws.commit()
        self.assertTrue(page.plates.cards[0].name.text().endswith("3/48"))
        i18n.set_language("fr")
        self.addCleanup(i18n.set_language, "en")
        ws.commit()
        self.assertEqual(page.list.item(0).text(), "Mark  (volume négatif)")

    def test_a_part_too_large_can_be_cut_when_slicing(self):
        from ui import dialogs
        ws, seen = self.w.ws, []
        ws.plate.items = [Item("Beam", ws.project.add_mesh(shapes.box(400, 20, 20)), [[110.0, 110.0]])]
        ws.commit()

        def ask(_parent, _title, _text, buttons, *_a):
            seen.append([k for k, _t, _v in buttons])
            return "fit"
        with mock.patch.object(dialogs, "ask", ask), mock.patch.object(self.w, "fit_bed") as fit:
            self.w.slice_current()
        self.assertEqual(seen, [["slice", "fit", "cancel"]])
        fit.assert_called_once_with(ws.plate.items[0])
        self.assertFalse(ws.busy)


if __name__ == "__main__":
    unittest.main()
