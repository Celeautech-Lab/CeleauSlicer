#!/usr/bin/env python3
"""Refreshes what the documentation takes from the code: heads, status, lists, tables of settings, contents.

  python tools/docs.py            writes docs/en and docs/fr
  python tools/docs.py --check    says what is not up to date, and changes nothing

What people write in a page is kept: its title and first line for a guide, everything after the head for all of them.
A function takes its title and its first line from its module. Status of a page: src/manual/status.py.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import extras  # noqa: E402
import manual  # noqa: E402
from manual import status, tables  # noqa: E402
from manual.tables import said  # noqa: E402

LANGUAGES = ("en", "fr")


def block(text: str, name: str, new: str) -> str:
    return re.sub(rf"<!-- {name} -->.*?<!-- /{name} -->", lambda _m: f"<!-- {name} -->\n{new}\n<!-- /{name} -->", text, flags=re.S)


def page(ident: str, group: str, got: dict, titles: dict) -> str:
    """The whole text of a page, in the language of the moment."""
    m = extras.ALL.get(ident)
    title, lead, body = got["title"], got["lead"], got["body"]
    if m is not None:
        title, lead = said(m.TITLE), said(m.TIP)
    out = [f"<!-- words: {got['words']} -->"] if got["words"] else []
    out += [f"[{said('Documentation')}](index.md) › {said(group)}", "", f"# {title}", "", lead, ""]
    short, long, _good = status.words(ident)
    if short:
        out += [f"> **{said(short)}.** {said(long)}", ""]
    if m is not None:
        out += [f"*{said('A plugin: off until you turn it on in the Plugins page.' if extras.is_plugin(ident) else 'Always there.')}*", ""]
        body = block(body, "settings", tables.of_feature(ident))
    if see := re.search(r"<!-- see: (.*?) -->", body):
        links = " · ".join(f"[{titles[i]}]({i}.md)" for i in see[1].split())
        body = body[:see.end()] + f"\n{links}"
    return "\n".join([*out, body]).rstrip() + "\n"


def index(contents, titles, leads) -> str:
    out = [f"# {said('Documentation')}", "", said("Everything about CeleauSlicer: guides, one page for each function, and every setting."), ""]
    out += [f"> **{said('Not tested on a printer yet.' if not status.PRINTED else 'Partly tested on a printer.')}** " + said("Each page says what was really tried. The list:") + f" [{titles['status']}](status.md)", ""]
    for group, idents in contents:
        out += [f"## {said(group)}", "", f"| {said('Page')} | {said('What it is')} |", "| --- | --- |"]
        for i in idents:
            mark = f" *({said('a plugin')})*" if extras.is_plugin(i) else ""
            first = manual.bare(leads[i])
            if i in extras.ALL:                             # the rest is on its page
                first = re.split(r"(?<=[.!?]) ", first)[0]
            out.append(f"| [{titles[i]}]({i}.md){mark} | {first} |")
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def tested(contents, titles) -> str:
    """Body of the page ``status``."""
    out = []
    for state, (short, long, _good) in status.STATES.items():
        mine = [i for _g, idents in contents for i in idents if status.of(i) == state]
        if mine or state == "printed":
            lines = [f"- [{titles[i]}]({i}.md)" + (f": {said(status.PRINTED[i])}" if i in status.PRINTED else "") for i in mine]
            out += [f"## {said(short)}", "", said(long), "", *(lines or [said("Nothing yet.")]), ""]
    return "\n".join(out).rstrip()


def build() -> dict[Path, str]:
    contents, out = [(g, [i for i in ids if not i.startswith("user_")]) for g, ids in manual.contents()], {}
    contents = [(g, ids) for g, ids in contents if ids]
    for lang in LANGUAGES:
        with tables.speaking(lang):
            folder, got = ROOT / "docs" / lang, {}
            for _g, idents in contents:
                for i in idents:
                    if i in manual.SETTINGS:
                        scope, tab = manual.SETTINGS[i]
                        name = said(tables.TABS.get(tab, tab))
                        got[i] = {"title": f"{said('Settings')}: {name}" if lang == "en" else f"{said('Settings')} : {name}", "words": "",
                                  "lead": said("Every setting of this tab: what it does, its usual value, its limits."), "body": tables.reference(scope, tab)}
                    elif i == "status":
                        got[i] = {"title": said("What was really tested"), "lead": said("The honest list: printed, simulated, or only calculated."), "words": "", "body": ""}
                    else:
                        got[i] = manual.parse((folder / f"{i}.md").read_text(encoding="utf-8"))
            titles = {i: said(extras.ALL[i].TITLE) if i in extras.ALL else g["title"] for i, g in got.items()}
            leads = {i: said(extras.ALL[i].TIP) if i in extras.ALL else g["lead"] for i, g in got.items()}
            got["status"]["body"] = tested(contents, titles)
            for group, idents in contents:
                for i in idents:
                    out[folder / f"{i}.md"] = page(i, group, got[i], titles)
            out[folder / "index.md"] = index(contents, titles, leads)
    return out


def main() -> int:
    check, late = "--check" in sys.argv[1:], []
    pages = build()
    for path, text in pages.items():
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            late.append(path)
            if not check:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8", newline="\n")
    alone = [p for lang in LANGUAGES for p in (ROOT / "docs" / lang).glob("*.md") if p not in pages]
    for p in alone:
        print(f"no function has this page any more, delete it: {p.relative_to(ROOT)}")
    print(f"{len(pages)} pages, {len(late)} {'not up to date' if check else 'written'}")
    return 1 if (check and late) or alone else 0


if __name__ == "__main__":
    sys.exit(main())
