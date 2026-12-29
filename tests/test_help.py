"""Help from anywhere: every control that is marked leads to a page, the search finds, the window shows."""
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import extras  # noqa: E402

extras.DEFAULT = True

import manual  # noqa: E402
from manual import markdown, places  # noqa: E402
from ui import i18n  # noqa: E402


class Pages(unittest.TestCase):
    def test_places_exist(self):
        pages = manual.pages("en")
        for title, page in {**places.TITLES, **places.TABS}.items():
            page, _, anchor = page.partition("#")
            self.assertIn(page, pages, title)
            self.assertTrue(not anchor or f'name="{anchor}"' in markdown.body(pages[page].body), title)
        for name in extras.ALL:
            self.assertIn(manual.find(f"feature:{name}")[0], pages, name)

    def test_every_setting_has_its_line(self):
        from slicer import schema
        pages = manual.pages("en")
        for s in schema.SETTINGS:
            if not s.hidden:
                self.assertTrue(s.tip, f"{s.key} has no explanation")
                page, anchor = manual.find(f"setting:{s.key}")
                self.assertIn(f'<a id="{anchor}"></a>', pages[page].body, s.key)

    def test_search(self):
        def first(text, language, most=1):
            return [h.page for h in manual.search(text, language)[:most]]
        for text, language, page in (("couture", "fr", "scarf"), ("Hauteur premiere couche", "fr", "settings-quality"), ("aimant", "fr", "inserts"), ("coasting", "en", "coast"),
                                     ("scarf seam", "fr", "scarf"), ("lightning infill", "en", "tree_infill"), ("claude", "en", "assistant"), ("layer_height", "en", "settings-quality"),
                                     ("retraction_length", "fr", "settings-printer"), ("safety", "en", "safety"), ("sécurité", "fr", "safety")):
            self.assertEqual(first(text, language), [page], text)
        self.assertIn("holes", first("trous trop petits", "fr", 3))
        self.assertEqual(manual.search("zzzz", "en"), [])
        self.assertEqual(manual.search("  ", "en"), [])
        self.assertEqual(manual.search("couture zzzz", "fr"), [])

    def test_markdown(self):
        out = markdown.body("# One & two\n\nA **bold** `a<b*c*` [link](x.md#y), *so*.\n\n1. first\n   - inside\n2. second\n\n| a | b |\n| --- | --- |\n| `x` | <a id=\"k\"></a>**y** \\| z |\n\n```\n<tag>\n```\n\n> **Note.** Text\n\n3. third")
        for piece in ('<a name="one--two"></a>One &amp; two</h1>', "<b>bold</b>", "a&lt;b*c*", '<a href="x.md#y">link</a>', "<i>so</i>", "<li>first<ul><li>inside</li></ul></li><li>second</li></ol>",
                      '<a name="k"></a><b>y</b> | z</td>', "&lt;tag&gt;", '<ol start="3"><li>third</li></ol>'):
            self.assertIn(piece, out)
        self.assertNotIn("<script", markdown.body("<script>alert(1)</script>"))
        for lang in ("en", "fr"):
            for ident, page in manual.pages(lang).items():
                text = re.sub(r"<pre>.*?</pre>|<span class=\"code\">.*?</span>", "", markdown.body(page.body), flags=re.S)
                self.assertNotRegex(text, r"\*\*|\]\(|^\s*\|", f"{lang}/{ident}")

    def test_parse(self):
        got = manual.parse("<!-- words: a b -->\n[Documentation](index.md) › X\n\n# Title\n\nWhat it is.\n\n> **Never printed.** Really.\n\n*Always there.*\n\n## How\n\n> kept\n")
        self.assertEqual(got, {"words": "a b", "title": "Title", "lead": "What it is.", "body": "## How\n\n> kept"})
        with self.assertRaises(ValueError):
            manual.parse("no title")


try:
    from extra_window import WindowCase
except unittest.SkipTest:
    WindowCase = None

if WindowCase is not None:
    from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
    from PySide6.QtGui import QHelpEvent, QMouseEvent
    from PySide6.QtWidgets import QApplication, QLabel, QMenu, QPushButton, QWidget

    from ui import help_marks
    from ui.help_marks import HelpMark

    class Window(WindowCase):
        def ctrl_click(self, w, at=None):
            at = QPointF(at if at is not None else w.rect().center())
            for kind, held in ((QEvent.Type.MouseButtonPress, Qt.MouseButton.LeftButton), (QEvent.Type.MouseButtonRelease, Qt.MouseButton.NoButton)):
                QApplication.sendEvent(w, QMouseEvent(kind, at, w.mapToGlobal(at), Qt.MouseButton.LeftButton, held, Qt.KeyboardModifier.ControlModifier))
            for _ in range(5):
                self.app.processEvents()

        @property
        def view(self):
            return self.w.help_page.view

        def test_marks_lead_somewhere(self):
            pages = manual.pages("en")
            seen = set()
            for w in self.w.findChildren(QWidget):
                if place := w.property("help"):
                    page, _anchor = manual.find(place)
                    self.assertIn(page, {*pages, "index"}, place)
                    seen.add(page)
            for page in ("models", "scarf", "engineer", "settings-quality", "assistant", "print_queue", "spoolman", "bed_mesh", "transition"):
                self.assertIn(page, seen)
            for a in self.w.prepare_page.more_menu.actions():
                if not a.isSeparator():
                    self.assertIn(manual.find(a.property("help") or "")[0], pages, a.text())

        def test_ctrl_click_opens_the_help_and_does_nothing_else(self):
            tool = self.w.prepare_page.tool["paint"]
            self.add(__import__("shapes").box(20, 20, 5))
            self.ctrl_click(tool)
            self.assertFalse(tool.isChecked())
            self.assertIs(self.w.stack.currentWidget(), self.w.help_page)
            self.assertEqual(self.view.now, "brush")
            self.w.show_page(0)
            name = self.w.prepare_page.editors["series:process"].rows["layer_height"][1].findChildren(QLabel)[0]
            self.ctrl_click(name)
            self.assertEqual(self.view.now, "settings-quality#layer_height")

        def test_menu(self):
            menu = self.w.prepare_page.more_menu
            menu.popup(QPoint(10, 10))
            action = next(a for a in menu.actions() if a.text() == "Stack copies…")
            with mock.patch.object(QMenu, "actionAt", lambda _m, _p: action):
                self.ctrl_click(menu, QPoint(5, 5))
            self.assertEqual(self.view.now, "stack")
            self.assertFalse(menu.isVisible())

        def test_frame_under_the_mouse(self):
            tool = self.w.prepare_page.tool["arrange"]
            QApplication.sendEvent(tool, QHelpEvent(QEvent.Type.ToolTip, QPoint(3, 3), QPoint(100, 100)))
            tip = help_marks.tip()
            self.assertTrue(tip.isVisible())
            self.assertIn("Arrange", tip.text.text())
            self.assertIn(i18n.keys("Ctrl"), tip.hint.text())
            QApplication.sendEvent(tool, QEvent(QEvent.Type.Leave))
            self.assertFalse(tip.isVisible())

        def test_search_page_and_history(self):
            view = self.view
            self.w.show_help()
            self.assertEqual(view.now, "index")
            view.find("bevelled seam")
            self.assertGreater(view.results.count(), 2)
            view._chosen(view.results.item(0))
            self.assertEqual(view.now, "scarf")
            view.follow("small_walls.md")
            self.assertEqual(view.now, "small_walls")
            self.assertIn("Small contours slower", view.reader.toPlainText())
            view.back()
            self.assertEqual(view.now, "scarf")
            view.forward()
            self.assertEqual(view.now, "small_walls")
            with mock.patch("ui.dialogs.open_url") as opened:
                view.follow("https://example.org")
                view.follow("../../LICENSE")
            self.assertEqual(opened.call_args_list[1].args[0].rpartition("/blob/")[2], "main/LICENSE")
            view.find("zzzz")
            self.assertFalse(view.none.isHidden())
            view.show_page("nowhere")
            self.assertEqual(view.now, "index")

        def test_over_a_window_that_waits(self):
            from ui.dialogs import Dialog
            from ui.help_page import HelpWindow
            d = Dialog(self.w, "Test benches")
            self.assertEqual(len(d.findChildren(HelpMark)), 1)
            d.open()
            with mock.patch.object(QApplication, "activeModalWidget", lambda: d):
                d.findChildren(HelpMark)[0].click()
            found = d.findChildren(HelpWindow)
            self.assertEqual([w.view.now for w in found], ["benches"])
            self.assertIsNot(self.w.stack.currentWidget(), self.w.help_page)
            d.reject()
            self.assertEqual(Dialog(self.w, "Anything").findChildren(HelpMark), [])

        def test_page_of_a_plugin_of_someone_else(self):
            from types import SimpleNamespace

            import plugins
            info = plugins.Info("noise", "Noise", "Makes noise.", "1.0", "<b>Bob</b>", "MIT", 1, french={"Noise": "Bruit"},
                                help="Turn it on.\n\n![x](https://bad.example/x.png)\n\n<img src='https://bad.example/y.png'>\n\n## Limits\n\n- None", help_fr="Allumez-le.")
            extras.ALL["user_noise"] = SimpleNamespace(EXTERNAL=plugins.External(info, True, loaded=True), PLUGIN=True, GROUP="user", FRENCH="", TITLE="Noise", TIP="Makes noise.", ORDER=100)
            self.addCleanup(manual.forget)
            self.addCleanup(extras.ALL.pop, "user_noise", None)
            self.view.refresh()
            self.w.show_help("plugin:noise")
            text = self.view.reader.toPlainText()
            for piece in ("Noise", "Turn it on.", "Limits", "Not checked by CeleauTech"):
                self.assertIn(piece, text)
            self.assertNotIn("bad.example", self.view.reader.toHtml())
            self.assertEqual(manual.pages("fr")["user_noise"].title, "Bruit")
            self.assertIn("Allumez-le.", manual.pages("fr")["user_noise"].body)

        def test_buttons_of_the_plugins_page(self):
            page = self.w.plugins_page
            self.w.go_to(page)
            mark = page.lines["curved_tops"].findChildren(HelpMark)[0]
            mark.click()
            self.assertEqual(self.view.now, "curved_tops")
            self.assertTrue(any("Never printed" in x.text() for x in page.lines["curved_tops"].findChildren(QLabel)))
            self.assertIsInstance(mark, QPushButton)


if __name__ == "__main__":
    unittest.main()
