"""The documentation: pages in Markdown (``docs/en``, ``docs/fr``), their table of contents, and the search.

The same files are read on GitHub and in the Help page, without a connection. ``tools/docs.py`` refreshes what comes from the
code: heads, lists, tables of settings. A plugin written by someone else brings its page in ``HELP`` (celeau_plugin.py).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache

import resources
from manual import status

GUIDE, FUNCTION, REFERENCE = "Guide", "Function", "Settings"
CONTENTS = (("Get started", ("features", "install", "first-print", "window", "simple-mode")),
            ("Prepare a plate", ("models", "brush", "settings-levels", "profiles", "filaments", "preview", "benches")),
            ("Printers", ("printer", "connect")),
            ("Several prints in a row", ("series", "transition", "planning", "celeau-file", "other-gcode")),
            ("Engineer mode", ("engineer", "experiments")),
            ("Plugins and AI", ("use-plugins", "plugins", "assistant")),
            ("Good to know", ("safety", "problems", "status", "options", "command-line")))
#: page of the reference: (scope, tab of the settings)
SETTINGS = {"settings-quality": ("process", "Quality"), "settings-strength": ("process", "Strength"), "settings-support": ("process", "Support"),
            "settings-speed": ("process", "Speed"), "settings-special": ("process", "Special"), "settings-multi": ("process", "Multi"),
            "settings-filament": ("filament", "Filament"), "settings-printer": ("printer", "Printer"), "settings-ejection": ("printer", "Ejection")}
SAME = {"engineer": "engineer"}         # functions whose page is a guide


@dataclass
class Page:
    id: str
    kind: str
    group: str                          # title of its part of the contents, in English
    title: str = ""
    lead: str = ""                      # what it is, in one or two lines
    body: str = ""                      # Markdown, after the head
    words: str = ""                     # other names that people search
    english: str = ""                   # the English title
    plugin: bool | None = None          # a function: is it off until the user turns it on?
    author: str = ""                    # of a plugin written by someone else


@dataclass
class Hit:
    page: str
    title: str
    kind: str
    about: str = ""
    anchor: str = ""
    score: float = field(default=0.0, repr=False)


def contents() -> list[tuple[str, list[str]]]:
    """[(title of a part, pages)], in the order of the table of contents."""
    import extras
    out = [(title, list(pages)) for title, pages in CONTENTS]
    for group, title in extras.GROUPS.items():
        names = [n for n, m in extras.ALL.items() if m.GROUP == group and n not in SAME]
        if names:
            out.append((title, names))
    return [*out, ("Every setting", list(SETTINGS))]


def folder(language: str):
    return resources.bundle_root() / "docs" / language


def parse(text: str) -> dict[str, str]:
    """What people wrote in a page: words for the search, title, first lines, then everything after the head made by tools/docs.py."""
    lines, words = text.split("\n"), ""

    def skip(what=lambda line: not line.strip()) -> None:
        while lines and what(lines[0]):
            del lines[0]
    if lines[0].startswith("<!-- words:"):
        words = lines.pop(0).removeprefix("<!-- words:").removesuffix("-->").strip()
    skip(lambda line: not line.strip() or "](index.md)" in line)
    if not lines or not lines[0].startswith("# "):
        raise ValueError("a page starts with its title, then one line that says what it is")
    title, lead = lines.pop(0)[2:].strip(), []
    skip()
    while lines and lines[0].strip():
        lead.append(lines.pop(0))
    skip()
    skip(lambda line: line.startswith("> "))                        # its status
    skip()
    skip(lambda line: re.fullmatch(r"\*[^*]+\*", line) is not None)  # a plugin, or always there
    return {"words": words, "title": title, "lead": " ".join(lead).strip(), "body": "\n".join(lines).strip()}


@lru_cache(4)
def pages(language: str) -> dict[str, Page]:
    import extras
    out, names = {}, {}
    for group, idents in contents():
        for ident in idents:
            m = extras.ALL.get(ident)
            kind = REFERENCE if ident in SETTINGS else FUNCTION if m is not None and ident not in SAME else GUIDE
            page = Page(ident, kind, group, plugin=extras.is_plugin(ident) if m is not None else None)
            if hasattr(m, "EXTERNAL"):
                _external(page, m, language)
            else:
                for lang in dict.fromkeys(("en", language)):        # the words of both languages find it
                    try:
                        got = parse((folder(lang) / f"{ident}.md").read_text(encoding="utf-8"))
                    except (OSError, ValueError):
                        continue
                    page.words += f" {got['words']}"
                    names.setdefault(ident, got["title"])
                    page.title, page.lead, page.body = got["title"], got["lead"], got["body"]
                page.english = names.get(ident, "")
                page.title = page.title or getattr(m, "TITLE", ident)
            out[ident] = page
    return out


def _external(page: Page, m, language: str) -> None:
    """The page of a plugin written by someone else, from what its file says."""
    from manual import tables
    info = m.EXTERNAL.info

    def own(text: str) -> str:
        return info.french.get(text, text) if language == "fr" else text
    page.title, page.english, page.lead, page.author, page.plugin = own(info.title), info.title, own(info.tip), info.author, True
    text = (info.help_fr if language == "fr" else "") or info.help
    page.body = re.sub(r"<[^>\n]*>|!\[[^\]]*\]\([^)]*\)", "", text).strip()         # words only: neither pictures nor HTML of someone else
    if rows := tables.of_feature(page.id):
        page.body += f"\n\n## {tables.said('Settings')}\n\n{rows}"


def forget() -> None:
    """The plugins changed."""
    pages.cache_clear()
    _index.cache_clear()


def find(ident: str) -> tuple[str, str]:
    """(page, place in the page) of ``page``, ``feature:NAME``, ``plugin:ID`` or ``setting:KEY``."""
    import extras
    what, _, name = ident.partition(":")
    if not name:
        page, _, anchor = ident.partition("#")
        return page, anchor
    if what == "plugin":
        return f"user_{name}", ""
    if what == "feature":
        return SAME.get(name, name), ""
    for n in extras.ALL:                                    # the page of a function says more than the reference
        if n not in SAME and name in extras.setting_keys(n):
            return n, name
    from slicer import schema
    s = schema.BY_KEY.get(name)
    return next((p for p, place in SETTINGS.items() if s is not None and place == (s.scope, s.page)), "settings-levels"), name


# ------------------------------------------------------------------ search
def plain(text: str) -> str:
    text = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9_.]+", " ", text.replace("œ", "oe").replace("’", "'")).strip()


def bare(text: str) -> str:
    """Markdown without its marks."""
    text = re.sub(r"```.*?```|<[^>]*>|!\[[^\]]*\]\([^)]*\)", " ", text, flags=re.S)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    return " ".join(re.sub(r"[*`#>|]|^\s*[-:| ]+$", " ", text, flags=re.M).split())


@lru_cache(4)
def _index(language: str) -> list[tuple[Hit, list[tuple[str, float]]]]:
    """[(what is shown, [(plain text, weight)])]."""
    from slicer import schema

    from manual import tables
    out = []
    for p in pages(language).values():
        heads = " ".join(re.findall(r"^#+ (.+)$", p.body, re.M))
        out.append((Hit(p.id, p.title, p.kind, bare(p.lead)),
                    [(plain(p.title), 12), (plain(p.english), 9), (plain(p.words), 8), (plain(p.lead), 4), (plain(heads), 3), *([(plain(bare(p.body)), 1)] if p.id != "status" else [])]))
    with tables.speaking(language):
        for s in schema.SETTINGS:
            if not s.hidden:
                page, anchor = find(f"setting:{s.key}")
                label, tip = tables.said(s.label), tables.said(s.tip)
                place = f"{tables.said(tables.TABS.get(s.page, s.page))} · {tables.said(s.group)}"
                out.append((Hit(page, label, "Setting", f"{place}. {tip}" if tip else place, anchor),
                            [(plain(label), 10), (plain(s.label), 7), (s.key, 7), (plain(tip), 2), (plain(place), 1)]))
    return out


def search(text: str, language: str, most: int = 40) -> list[Hit]:
    """The best places first. Every word must be found, at least its beginning."""
    words, out = plain(text).split(), []
    if not words:
        return []
    for hit, texts in _index(language):
        total = 0.0
        for w in words:
            best = 0.0
            for content, weight in texts:
                if content == w or f" {w} " in f" {content} ":
                    best = max(best, weight)
                elif f" {w}" in f" {content}":
                    best = max(best, 0.7 * weight)
                elif len(w) > 3 and w in content:
                    best = max(best, 0.3 * weight)
            if not best:
                break
            total += best
        else:
            whole = plain(text)
            total += 10 * (texts[0][0] == whole) + 5 * texts[0][0].startswith(whole)
            total -= 0.5 * (hit.kind == "Setting")          # a page explains more than a line of the reference
            out.append((total, hit))
    return [h for _t, h in sorted(out, key=lambda e: -e[0])[:most]]


__all__ = ["CONTENTS", "FUNCTION", "GUIDE", "Hit", "Page", "REFERENCE", "SETTINGS", "contents", "find", "forget", "pages", "parse", "search", "status"]
