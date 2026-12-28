"""Parts of the pages that come from the code: tables of settings, heads, lists."""

from __future__ import annotations

import contextlib

TABS = {"Multi": "Several filaments"}


def said(text: str) -> str:
    """Text in the language of the window."""
    from ui import i18n
    return i18n.tr(text)


@contextlib.contextmanager
def speaking(language: str):
    """Another language for a while: the pages of both are written by the same program."""
    from ui import i18n
    before = i18n.language
    if language != before:
        i18n.set_language(language)
    try:
        yield
    finally:
        if language != before:
            i18n.set_language(before)


def _number(v) -> str:
    return f"{v:g}" if isinstance(v, float) else str(v)


def _default(s) -> str:
    if s.choices:
        return said(next((label for value, label in s.choices if value == s.default), str(s.default)))
    if isinstance(s.default, bool):
        return said("turned on") if s.default else said("turned off")
    if s.kind == "text":
        return "—"
    if s.tip.startswith("0 = automatic") and s.default == 0:
        return "auto"
    return f"{_number(s.default)} {said(s.unit)}".strip()


def _range(s) -> str:
    if s.choices:
        return ", ".join(said(label) for _v, label in s.choices)
    if s.kind in ("bool", "text"):
        return ""
    return f"{_number(s.lo)} – {_number(s.hi)}" if s.hi < 1e6 else f"≥ {_number(s.lo)}"


def table(settings, places: bool = True) -> str:
    """Name, what it does, usual value, limits. Each line can be reached: #key."""
    def cell(text: str) -> str:
        return " ".join(text.replace("|", "\\|").replace("<", "&lt;").split())
    out = [f"| {said('Setting')} | {said('What it does')} | {said('At first')} | {said('Limits or choices')} |", "| --- | --- | --- | --- |"]
    for s in settings:
        tip = said(s.tip)
        level = said("For one object too.") if s.per_object and places else ""
        out.append(f'| <a id="{s.key}"></a>**{cell(said(s.label))}**<br>`{s.key}` | {cell(" ".join(t for t in (tip, level) if t))} | {cell(_default(s))} | {cell(_range(s))} |')
    return "\n".join(out)


def of_feature(name: str) -> str:
    import extras
    from slicer import schema
    keys = extras.setting_keys(name)
    rows = [s for s in schema.SETTINGS if s.key in keys and not s.hidden]
    return table(rows) if rows else ""


def reference(scope: str, tab: str) -> str:
    """Every setting of a tab, group by group."""
    from slicer import schema
    out = []
    mine = [s for s in schema.SETTINGS if s.scope == scope and s.page == tab and not s.hidden]
    for group in dict.fromkeys(s.group for s in mine):
        out.append(f"## {said(group)}\n\n{table([s for s in mine if s.group == group])}")
    return "\n\n".join(out)
