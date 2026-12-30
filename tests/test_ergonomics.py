"""Finding one's way: first window, guide, rings around the part, favorites, what a change touches, what is shown when."""
import math
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]

import numpy as np  # noqa: E402

from slicer.project import Item, Project, angles, euler  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


class Turns(unittest.TestCase):
    def test_angles_give_the_same_rotation(self):
        r = np.random.default_rng(3)
        for k in range(300):
            a = r.uniform(-180, 180, 3)
            if k % 4 == 0:
                a[1] = r.choice([90, -90])          # where two of the angles do the same thing
            self.assertLess(np.abs(euler(*angles(euler(*a))) - euler(*a)).max(), 1e-6, a)

    def test_turns_around_the_axes_of_the_bed(self):
        for axis in range(3):
            item = Item("x", "m", rotation=[20.0, -35.0, 70.0])
            step = [0.0, 0.0, 0.0]
            step[axis] = 50.0
            wanted = euler(*step) @ euler(*item.rotation)
            Project.turn(item, axis, 50.0)
            self.assertLess(np.abs(euler(*item.rotation) - wanted).max(), 1e-6)
        item = Item("x", "m")
        for _ in range(4):
            Project.turn(item, 0, 90)
        self.assertLess(np.abs(euler(*item.rotation) - np.eye(3)).max(), 1e-6)


try:
    from extra_window import WindowCase
except unittest.SkipTest:
    WindowCase = None

if WindowCase is not None:
    from PySide6.QtCore import QEvent, QPointF, Qt
    from PySide6.QtGui import QImage, QMouseEvent
    from PySide6.QtWidgets import QApplication

    import settings
    import shapes
    from ui import welcome
    from ui.gizmo import SIZE, caught, turn_matrix
    from ui.settings_panel import FAVORITES, USUAL

    class Mouse(WindowCase):
        def setUp(self):
            super().setUp()
            self.page, self.view, self.ws = self.w.prepare_page, self.w.prepare_page.view, self.w.ws
            self.w.resize(1366, 760)
            self.item = self.add(shapes.box(40, 30, 20))
            self.app.processEvents()

        def send(self, kind, at, button=Qt.MouseButton.LeftButton, held=Qt.MouseButton.LeftButton, keys=Qt.KeyboardModifier.NoModifier):
            QApplication.sendEvent(self.view, QMouseEvent(kind, at, self.view.mapToGlobal(at), button, held, keys))

        def drag(self, points, keys=Qt.KeyboardModifier.NoModifier, end=True):
            points = [QPointF(*p) for p in points]
            self.send(QEvent.Type.MouseMove, points[0], Qt.MouseButton.NoButton, Qt.MouseButton.NoButton)
            self.send(QEvent.Type.MouseButtonPress, points[0])
            for p in points[1:]:
                self.send(QEvent.Type.MouseMove, p, Qt.MouseButton.NoButton, keys=keys)
            if end:
                self.send(QEvent.Type.MouseButtonRelease, points[-1], held=Qt.MouseButton.NoButton, keys=keys)

        def ring(self, axis):
            g = self.view.gizmo
            return g.screen(g.rings(g.target())[axis])

        def test_ring_turns_the_part(self):
            ring = self.ring(2)                     # 97 points for a whole turn
            self.assertEqual(self.view.gizmo.under(QPointF(*ring[60])), 2)
            self.drag(ring[60:85])                  # 24 steps of 3.75°
            self.assertEqual(self.item.rotation, [0.0, 0.0, 90.0])
            self.assertEqual([round(v, 2) for v in self.ws.project.size(self.item)], [30.0, 40.0, 20.0])
            self.assertEqual(self.item.copies, [[110.0, 110.0]])          # turned, not moved
            self.ws.undo()
            self.assertEqual(self.ws.plate.items[0].rotation, [0.0, 0.0, 0.0])

        def test_more_than_one_turn_and_back(self):
            ring = self.ring(2)
            way = [ring[(60 + k) % 96] for k in range(0, 100)]
            self.drag(way)                          # 99 steps: 371.25°, that is 11
            self.assertAlmostEqual(self.item.rotation[2], 11.0)

        def test_the_other_rings_are_those_of_the_bed(self):
            self.page.rotate(2, 90)
            for axis in (0, 1):
                before = euler(*self.item.rotation)
                ring = self.ring(axis)
                k = next(k for k in range(4, len(ring) - 20) if self.view.gizmo.under(QPointF(*ring[k])) == axis)
                self.drag(ring[k:k + 9])
                turned = euler(*self.item.rotation) @ before.T
                self.assertAlmostEqual(turned[axis, axis], 1.0, 6)
                self.assertGreater(abs(math.degrees(math.acos(min(1.0, (np.trace(turned) - 1) / 2)))), 15)
                self.assertAlmostEqual(float(self.ws.project.geometry(self.item)[..., 2].min()), 0.0, 4)      # still on the bed

        def test_seen_from_its_edge(self):
            self.view.look("front")
            ring = self.ring(2)
            at = next(p for p in ring if self.view.gizmo.under(QPointF(*p)) == 2)
            self.drag([at, at + [20, 0], at + [45, 0]])
            self.assertNotEqual(self.item.rotation[2], 0.0)

        def test_magnet(self):
            self.assertEqual([caught(a, False) for a in (43.0, 47.9, 50.4, -91.0, 178)], [45.0, 45.0, 50.0, -90.0, 180.0])
            self.assertEqual(caught(43.26, True), 43.3)
            for axis in range(3):
                step = [0, 0, 0]
                step[axis] = 33
                np.testing.assert_allclose(turn_matrix(axis, 33), euler(*step), atol=1e-12)

        def test_corner_resizes_in_whole_millimeters(self):
            g = self.view.gizmo
            corner = max(g.screen(g.corners(g.target())), key=lambda p: p[0])
            foot = g.screen(g.target()[2])[0]
            self.assertEqual(g.under(QPointF(*corner)), SIZE)
            self.drag([corner, corner + (corner - foot) * 0.26])
            size = self.ws.project.size(self.item)
            self.assertAlmostEqual(float(size[0]), 50.0, 3)
            np.testing.assert_allclose(size / size[0] * 40, [40, 30, 20], atol=1e-3)
            corner = max(g.screen(g.corners(g.target())), key=lambda p: p[0])
            self.drag([corner, corner + (corner - foot) * 0.133], keys=Qt.KeyboardModifier.ShiftModifier)
            self.assertNotAlmostEqual(float(self.ws.project.size(self.item)[0]) % 1, 0.0, 2)

        def test_nothing_before_the_button_is_released(self):
            ring = self.ring(2)
            self.drag(ring[60:85], end=False)
            self.assertEqual(self.item.rotation, [0.0, 0.0, 0.0])
            self.assertIn("90°", self.view.gizmo.words())
            self.page._escape()
            self.assertIsNone(self.view.gizmo.drag)
            self.send(QEvent.Type.MouseButtonRelease, QPointF(*ring[84]), held=Qt.MouseButton.NoButton)
            self.assertEqual((self.item.rotation, self.ws.can_undo), ([0.0, 0.0, 0.0], True))
            self.assertTrue(self.ws.selection)

        def test_no_handles_while_another_tool_is_used(self):
            g = self.view.gizmo
            self.assertIsNotNone(g.target())
            for tool in ("paint", "flat"):
                self.page.tool[tool].click()
                self.assertIsNone(g.target(), tool)
                self.page.tool[tool].click()
            self.view.on_click = lambda *_: None
            self.assertIsNone(g.target())
            self.view.on_click = None
            self.ws.select(set())
            self.assertIsNone(g.target())

        # -------------------------------------------------------- panel
        def test_what_a_change_touches_is_said(self):
            page, ws = self.page, self.ws
            self.w.set_series(False)
            self.assertEqual((page.level, page.level_hint.text(), page.level_other.text()), ("series", "You are changing all the parts", "Only this part"))
            self.assertEqual(page.levels._buttons["series"].text(), "Everything")
            page.level_other.click()
            self.assertEqual((page.level, page.level_hint.text(), page.level_other.text()), ("object", "You are changing Part only", "Change everything"))
            page.level_other.click()
            self.assertEqual(page.level, "series")
            self.w.set_series(True)
            self.assertEqual((page.level_hint.text(), page.levels._buttons["series"].text()), ("You are changing the whole series", "Series"))
            page._picked((self.item.id, 0), False)              # a click on the part
            self.assertEqual(page.level, "object")
            page._picked(None, False)                           # a click beside it
            self.assertEqual((page.level, page.level_other.isHidden()), ("series", True))
            page.show_level("plate")
            self.assertEqual(page.level_hint.text(), f"You are changing {ws.plate.name} only")
            page.edit_scope("printer")
            self.assertEqual(page.level_hint.text(), "You are changing the printer P")

        def test_names_are_not_translated(self):
            from ui import i18n
            i18n.set_language("fr")
            self.addCleanup(i18n.set_language, "en")
            self.item.name = "Speed"
            self.page.show_level("object")
            self.assertEqual(self.page.level_hint.text(), "Vous modifiez seulement Speed")

        def test_only_the_tools_that_can_be_used(self):
            page = self.page
            shown = lambda: {n for n, b in page.tool.items() if not b.isHidden()}          # noqa: E731
            self.assertEqual(shown(), set(page.tool))
            self.ws.select(set())
            self.assertEqual(shown(), {"add", "arrange", "fit", "bench", "paint", "volume"})
            self.assertEqual([x.isHidden() for x in page._tool_lines], [False, True])
            self.w.set_level("simple")
            self.assertEqual(shown(), {"add", "arrange", "fit"})
            self.w.set_level("complete")
            self.ws.select({(self.item.id, 0)})
            self.ws.delete_selection()
            self.assertEqual(shown(), {"add", "arrange", "fit", "bench"})

        def test_profiles_on_one_line(self):
            page = self.page
            self.w.resize(1366, 760)
            self.app.processEvents()
            self.assertTrue(page.profiles_box.isHidden())                 # a low window
            self.assertEqual(page.fold._short, "P  ·  Generic PLA  ·  0.20 mm Standard")
            self.w.resize(1366, 1100)
            self.app.processEvents()
            self.assertFalse(page.profiles_box.isHidden())
            page.fold.click()
            self.assertTrue(page.profiles_box.isHidden())
            self.assertIs(settings.load_folded(), True)                   # chosen: whatever the height
            self.w.resize(1366, 760)
            self.app.processEvents()
            page.fold.click()
            self.w.resize(1366, 770)
            self.app.processEvents()
            self.assertFalse(page.profiles_box.isHidden())
            page.fold.click()
            self.ws.set_preset("printer", "")
            self.assertEqual((page.profiles_box.isHidden(), page.fold.isEnabled()), (False, False))       # there is a printer to choose

        def visible(self, panel):
            return [k for k, row in panel.rows.items() if not row[1].isHidden()]

        def test_favorites(self):
            panel, other = self.page.editors["series:process"], self.page.editors["object"]
            self.assertEqual(panel.page, FAVORITES)
            self.assertEqual(set(self.visible(panel)), set(USUAL))
            self.assertIsNone(settings.load_favorites())
            panel.show_page("Speed")
            panel.stars["outer_wall_speed"].click()
            self.assertIn("outer_wall_speed", settings.load_favorites())
            self.assertTrue(other.stars["outer_wall_speed"].isChecked())
            panel.show_page(FAVORITES)
            self.assertIn("outer_wall_speed", self.visible(panel))
            self.assertTrue(all(h.isHidden() for h in panel._heads))
            for key in settings.load_favorites():
                panel.star(key, False)
            self.assertEqual((self.visible(panel), panel.no_star.isHidden(), panel.usual.isHidden()), ([], False, False))
            panel.usual.click()
            self.assertEqual(set(self.visible(panel)), set(USUAL))
            panel.search.setText("retraction")
            self.assertFalse(set(self.visible(panel)) & set(USUAL))
            panel.show_page("Quality")
            self.assertFalse(panel._heads[0].isHidden())
            self.assertFalse(self.page.editors["series:printer"].stars)          # the everyday settings are those of the print

        # -------------------------------------------------------- menu and icon
        def test_names_under_the_icons(self):
            bar = self.w.sidebar
            self.assertEqual((bar.width(), {b.accessibleName() for b in bar.buttons} >= {"Prepare", "Preview", "Printer", "Help"}), (84, True))
            button = bar.buttons[1]
            image = button.grab().toImage().convertToFormat(QImage.Format.Format_RGB32)
            ratio = image.height() / button.height()
            rows = [y for y in range(image.height()) if len({image.pixel(x, y) for x in range(image.width())}) > 1]
            self.assertGreater(sum(y > 30 * ratio for y in rows), 6)             # something is written under the picture
            self.w.resize(1700, 1000)
            self.app.processEvents()
            self.assertEqual((bar.width(), button.text().strip()), (220, "Preview"))

        def test_every_page_of_the_menu_fits(self):
            self.w.resize(self.w.minimumSize())
            self.app.processEvents()
            last = [b for b in self.w.sidebar.buttons if not b.isHidden()][-1]
            self.assertGreaterEqual(last.height(), 44)
            self.assertLess(last.y() + last.height(), self.w.sidebar.footer.y() + 2)

        # -------------------------------------------------------- guide
        def test_guide_from_the_printer_to_the_file(self):
            tour, ws = self.w.tour, self.ws
            ws.new()
            ws.set_preset("printer", "")
            self.w.show_help()
            self.w.help_page.tour_btn.click()
            self.assertEqual((tour.running, self.w.stack.currentWidget()), (True, self.page))
            self.assertEqual((tour.bubble.title.text(), tour.bubble.count.text()[:2], tour.bubble.back.isHidden()), ("Describe your printer", "1 ", True))
            self.assertFalse(self.page.profiles_box.isHidden())
            tour._look()
            self.assertEqual(tour.at, 0)                        # nothing done yet
            ws.set_preset("printer", "P")
            tour._look()
            self.assertEqual(tour.bubble.title.text(), "Choose the filament")
            tour.bubble.next.click()
            self.assertEqual(tour.bubble.action.text(), "Use the 20 mm cube")
            tour.bubble.action.click()
            tour._look()
            self.assertEqual([round(float(v), 3) for v in ws.project.size(ws.plate.items[0])], [20.0, 20.0, 20.0])
            self.assertEqual((ws.plate.items[0].name, tour.bubble.title.text()), ("Cube 20 mm", "The settings"))
            tour.bubble.next.click()
            tour.bubble.next.click()
            self.assertEqual(tour.bubble.title.text(), "Slice")
            tour.bubble.action.click()
            self.wait(lambda: tour.bubble.title.text() == "Read the layers")
            self.assertIs(self.w.stack.currentWidget(), self.w.preview_page)
            self.w.show_page(0)                                  # gone somewhere else: the way back
            tour._look()
            self.assertEqual((tour.bubble.action.text(), tour.veil.hole.isNull()), ("Show me where", True))
            tour.bubble.action.click()
            self.assertIs(self.w.stack.currentWidget(), self.w.preview_page)
            while tour.running:
                last = tour.bubble.title.text()
                tour.bubble.next.click()
            self.assertEqual(last, "You know the essentials")
            self.assertIsNone(tour.bubble)

        def test_guide_with_the_keyboard_and_with_a_user_who_goes_ahead(self):
            from PySide6.QtCore import Qt
            from PySide6.QtTest import QTest
            tour = self.w.tour
            tour.start()
            tour.add_cube()
            for at in (1, 2):
                QTest.keyClick(tour.bubble.next, Qt.Key.Key_Return)
                self.assertEqual(tour.at, at)
            self.w.slice_current()                               # four steps too early
            self.wait(lambda: tour.bubble.title.text() == "Read the layers")
            tour.bubble.back.click()
            self.assertEqual((tour.bubble.title.text(), self.w.stack.currentWidget()), ("Slice", self.page))
            tour._look()
            self.assertEqual(tour.bubble.title.text(), "Slice")  # back is back
            self.w.slice_current()                               # already sliced: only the page changes
            tour._look()
            self.assertEqual(tour.bubble.title.text(), "Read the layers")
            QTest.keyClick(tour.bubble.next, Qt.Key.Key_Escape)
            self.assertFalse(tour.running)

        def test_the_settings_of_an_object_have_room(self):
            from unittest import mock
            with mock.patch.object(self.page, "height", return_value=902):       # the window as it opens on Windows
                for level, open_ in (("series", True), ("object", False), ("plate", True)):
                    self.page.show_level(level)
                    self.assertEqual(self.page.fold.isChecked(), open_, level)

        def test_names_of_the_licenses_are_not_cut(self):
            from ui.licenses_dialog import LicensesDialog
            dialog = LicensesDialog(self.w)
            dialog.show()
            for title, chip in dialog.chips.items():
                self.assertGreaterEqual(chip.width(), chip.sizeHint().width(), title)
            dialog.close()

        def test_star_shows_from_the_name_of_the_setting(self):
            from unittest import mock
            from PySide6.QtCore import QEvent, QPoint
            from ui import settings_panel
            panel = self.page._editor()
            star = panel.stars["layer_height"]
            line = star.parentWidget()
            with mock.patch.object(settings_panel.QCursor, "pos", return_value=line.mapToGlobal(QPoint(40, 5))):
                panel.eventFilter(line, QEvent(QEvent.Type.Enter))
                panel.eventFilter(line, QEvent(QEvent.Type.Leave))       # the frame of the help came over the line
                panel._still_near()
                self.assertTrue(star.near)
            with mock.patch.object(settings_panel.QCursor, "pos", return_value=line.mapToGlobal(QPoint(40, 500))):
                panel._still_near()
            self.assertFalse(star.near)

        def test_guide_shows_what_is_there(self):
            tour = self.w.tour
            for level, series, wanted in (("simple", False, "What is this part for?"), ("complete", True, "Several parts in a row")):
                self.w.set_level(level)
                self.w.set_series(series)
                tour.start()
                titles = [s.title for s in tour.steps]
                self.assertIn(wanted, titles)
                self.assertEqual("Several parts in a row" in titles, series)
                for k in range(len(titles)):
                    tour.go(k)
                    room = self.w.centralWidget().rect()
                    self.assertTrue(room.contains(tour.bubble.geometry()), titles[k])
                    self.assertGreaterEqual(tour.bubble.text.height(), tour.bubble.text.heightForWidth(tour.bubble.text.width()), titles[k])
                    if tour.w.stack.currentWidget() is tour.steps[k].page and titles[k] not in ("Read the layers", "Print"):
                        self.assertFalse(tour.veil.hole.isNull(), titles[k])
                tour.bubble.stop.click()
                self.assertFalse(tour.running)

        # -------------------------------------------------------- first window
        def test_asked_once_and_only_on_a_new_computer(self):
            self.assertFalse(welcome.wanted())                  # there is a printer
            with mock.patch.object(welcome.profiles, "names", return_value=[]):
                self.assertTrue(welcome.wanted())
                import assistant
                assistant.save(assistant.Config(on=True))        # an AI may have opened the application: nobody to answer
                self.assertFalse(welcome.wanted())
                assistant.save(assistant.Config(on=False))
                self.assertTrue(welcome.wanted())
                settings.save_options(welcomed=True)
                self.assertFalse(welcome.wanted())

        def test_answers(self):
            from ui import i18n
            self.addCleanup(i18n.set_language, "en")
            seen = []

            def answer(dlg):
                seen.append((dlg.language, dlg.windowTitle(), dlg.who, dlg.level.value()))
                if len(seen) == 1:
                    dlg.choices[welcome.KNOWN].click()
                    self.assertEqual(dlg.level.value(), "complete")             # what those who know usually want
                    dlg.tongue._buttons["fr"].click()
                elif len(seen) == 2:
                    self.assertTrue(dlg.choices[welcome.KNOWN].isChecked())
                    dlg.choices[welcome.FIRST].click()
                    dlg.result_key = "start"
            with mock.patch.object(welcome.WelcomeDialog, "exec", answer):
                self.assertEqual(welcome.ask(), welcome.FIRST)
            self.assertEqual(seen, [("en", "Welcome to CeleauSlicer", "first", "simple"), ("fr", "Bienvenue dans CeleauSlicer", "known", "complete")])
            kept = settings.load_options()
            self.assertEqual((settings.load_language(), kept["simple_mode"], kept["welcomed"]), ("fr", True, True))
            self.assertTrue(QApplication.instance().quitOnLastWindowClosed())
            with mock.patch.object(welcome.WelcomeDialog, "exec", lambda dlg: None):       # closed without an answer
                self.assertEqual(welcome.ask(), "")
            self.assertTrue(settings.load_options()["simple_mode"])

        def test_the_window_comes_after_the_question(self):
            import gui
            for answer, guided in ((welcome.FIRST, True), (welcome.KNOWN, False)):
                with mock.patch.object(welcome, "wanted", return_value=True), mock.patch.object(welcome, "ask", return_value=answer):
                    _app, w = gui.create_app(["test"], welcome=True)
                self.assertEqual(w.guided, guided)
                self.leave(w)


class Icon(unittest.TestCase):
    def test_files(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow not installed")
        folder = ROOT / "assets" / "icon"
        with Image.open(folder / "app_icon.ico") as ico:
            self.assertEqual({s[0] for s in ico.info["sizes"]}, {16, 20, 24, 32, 40, 48, 64, 128, 256})
        for name, size in (("app_icon", 1024), ("app_icon_32", 32), ("app_icon_24", 24), ("app_icon_16", 16)):
            with Image.open(folder / f"{name}.png") as im:
                self.assertEqual((im.size, im.convert("RGBA").getpixel((0, 0))[3]), ((size, size), 0), name)         # round corners
        with Image.open(ROOT / "assets" / "images" / "app_mark.png") as mark:
            self.assertEqual(mark.mode, "RGBA")


if __name__ == "__main__":
    unittest.main()
