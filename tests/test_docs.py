"""The documentation: links that go somewhere, pictures that are used, what the guides and the application say alike."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
PAGES = [p for p in ROOT.rglob("*.md") if not {".git", "third_party", ".venv", "venv", "node_modules", "dist", "build"} & set(p.parts)]


def anchors(text: str) -> set[str]:
    return {re.sub(r"[^\w\- ]", "", t.lower()).strip().replace(" ", "-") for t in re.findall(r"^#+ (.+)$", text, re.M)}


class Docs(unittest.TestCase):
    def test_links_and_pictures(self):
        used = set()
        for page in PAGES:
            text = re.sub(r"```.*?```", "", page.read_text(encoding="utf-8"), flags=re.S)
            for link in re.findall(r"\]\(([^)\s]+)\)", text):
                if link.startswith(("http", "mailto:")):
                    continue
                path, _, anchor = link.partition("#")
                target = (page.parent / path).resolve() if path else page
                self.assertTrue(target.exists(), f"{page.relative_to(ROOT)}: {link}")
                used.add(target)
                if anchor:
                    self.assertIn(anchor, anchors(target.read_text(encoding="utf-8")), f"{page.relative_to(ROOT)}: {link}")
        for picture in (ROOT / "media").glob("*.png"):
            self.assertIn(picture.resolve(), used, f"{picture.name} is not used")

    def test_numbers(self):
        import extras
        from slicer import schema
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        count = sum(extras.is_plugin(n) for n, m in extras.ALL.items() if not hasattr(m, "EXTERNAL"))
        self.assertIn(f"{count} come with it", readme)
        self.assertIn(f"{len(schema.BY_KEY['infill_pattern'].choices)} infill patterns", readme)
        french = (ROOT / "README.fr.md").read_text(encoding="utf-8")
        self.assertIn(f"{count} sont fournis", french)

    def test_what_comes_from_the_code_is_up_to_date(self):
        sys.path.insert(0, str(ROOT / "tools"))
        import docs
        for path, text in docs.build().items():
            self.assertEqual(path.read_text(encoding="utf-8"), text, f"{path.name}: run python tools/docs.py")

    def test_the_version_is_the_same_everywhere(self):
        import app_info
        self.assertIn(f"  TAG: v{app_info.VERSION}\n", (ROOT / ".github/workflows/build.yml").read_text(encoding="utf-8"))
        self.assertIn(f"## {app_info.VERSION} ", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))
        for name in ("README.md", "README.fr.md"):
            self.assertRegex((ROOT / name).read_text(encoding="utf-8"), rf"\*\*(Status|État) ?: {re.escape(app_info.VERSION)}[.,]")

    def test_both_languages_say_the_same_things(self):
        import manual
        en, fr = manual.pages("en"), manual.pages("fr")
        self.assertEqual(set(en), set(fr))
        for ident, page in en.items():
            other = fr[ident]
            self.assertTrue(page.body and other.body and page.lead and other.lead, ident)
            for what in (r"^## ", r"^\d+\. ", r"^- ", r"^\|", r"!\[", r"\]\([\w-]+\.md"):
                count = [len(re.findall(what, p.body, re.M)) for p in (page, other)]
                self.assertLessEqual(abs(count[0] - count[1]), 3 if ident == "assistant" else 0, f"{ident}: {what} {count}")

    def test_the_status_is_said_on_every_page(self):
        from manual import status
        for lang, never in (("en", "Never printed"), ("fr", "Jamais imprimé")):
            for page in (ROOT / "docs" / lang).glob("*.md"):
                if page.stem not in (*status.NONE, "index"):
                    self.assertRegex(page.read_text(encoding="utf-8"), r"(?m)^> \*\*[^*]+\.\*\* ", page.name)
            self.assertIn(f"**{never}.**", (ROOT / "docs" / lang / "scarf.md").read_text(encoding="utf-8"))
        for page in (*status.PAGES, *status.PRINTED):
            self.assertTrue((ROOT / "docs" / "en" / f"{page}.md").exists(), page)


if __name__ == "__main__":
    unittest.main()
