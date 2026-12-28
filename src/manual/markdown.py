"""The Markdown of the documentation, turned into the HTML that a Qt text view knows. Only what these pages use."""

from __future__ import annotations

import html
import re

_CODE = re.compile(r"`([^`]+)`")
_ITEM = re.compile(r"^(\s*)([-*]|\d+\.) +(.*)$")


def inline(text: str) -> str:
    """Bold, italic, code, links, pictures of a line."""
    kept: list[str] = []

    def keep(piece: str) -> str:
        kept.append(piece)
        return f"\0{len(kept) - 1}\0"
    text = re.sub(r"<!--.*?-->", "", text)
    text = _CODE.sub(lambda m: keep(f'<span class="code">{html.escape(m[1])}</span>'), text)
    text = re.sub(r'<a id="([\w-]+)"></a>', lambda m: keep(f'<a name="{m[1]}"></a>'), text)
    text = re.sub(r"<br ?/?>", lambda _m: keep("<br>"), text)
    text = html.escape(html.unescape(text), quote=False)
    text = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", lambda m: keep(f'<img src="{html.escape(m[2])}" alt="{html.escape(m[1])}">'), text)
    text = re.sub(r"\[([^\]]*)\]\(([^)\s]+)\)", lambda m: f'<a href="{html.escape(m[2])}">{m[1]}</a>', text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?<![\w*])\*([^*\s][^*]*?)\*(?![\w*])", r"<i>\1</i>", text)
    while "\0" in text:
        text = re.sub(r"\0(\d+)\0", lambda m: kept[int(m[1])], text)
    return text


def slug(title: str) -> str:
    """Name of a title in a link, as GitHub makes it."""
    title = re.sub(r"[`*]|<[^>]*>", "", title)
    return re.sub(r"[^\w\- ]", "", title.lower()).strip().replace(" ", "-")


def _cells(line: str) -> list[str]:
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip().strip("|") if not line.strip().endswith("\\|") else line.strip()[1:])]


def _table(rows: list[str]) -> str:
    head, body = _cells(rows[0]), [_cells(r) for r in rows[2:]]
    out = ['<table class="grid" cellspacing="0" cellpadding="7" width="100%">']
    if any(head):
        out.append("<tr>" + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr>")
    for row in body:
        out.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in row) + "</tr>")
    return "".join([*out, "</table>"])


def _list(lines: list[str]) -> str:
    """Items, with those that are deeper inside them, and the text that goes on under an item."""
    first = _ITEM.match(lines[0])
    depth, numbered = len(first[1]), first[2][0].isdigit()
    items: list[tuple[str, list[str]]] = []
    for line in lines:
        m = _ITEM.match(line)
        if m and len(m[1]) <= depth:
            items.append((m[3], []))
        else:
            items[-1][1].append(line)
    tag = f'ol start="{int(first[2][:-1])}"' if numbered else "ul"
    out = [f"<{tag}>"]
    for text, more in items:
        more = [x for x in more if x.strip()]
        plain = []
        while more and not _ITEM.match(more[0]):
            plain.append(more.pop(0).strip())
        out.append(f"<li>{inline(' '.join([text, *plain]))}{_list(more) if more else ''}</li>")
    out.append("</ol>" if numbered else "</ul>")
    return "".join(out)


def body(text: str) -> str:
    out, lines = [], re.sub(r"<!--.*?-->", "", text, flags=re.S).split("\n")
    n = 0
    while n < len(lines):
        line = lines[n]
        if not line.strip():
            n += 1
        elif line.startswith("```"):
            end = next((k for k in range(n + 1, len(lines)) if lines[k].startswith("```")), len(lines))
            code = html.escape("\n".join(lines[n + 1:end]))
            out.append(f'<table class="box" cellspacing="0" cellpadding="10" width="100%"><tr><td><pre>{code}</pre></td></tr></table>')
            n = end + 1
        elif m := re.match(r"(#{1,4}) +(.*)", line):
            level = len(m[1])
            out.append(f'<h{level}><a name="{slug(m[2])}"></a>{inline(m[2])}</h{level}>')
            n += 1
        elif line.lstrip().startswith("|") and n + 1 < len(lines) and re.fullmatch(r"[\s|:-]+", lines[n + 1]):
            end = n
            while end < len(lines) and lines[end].lstrip().startswith("|"):
                end += 1
            out.append(_table(lines[n:end]))
            n = end
        elif _ITEM.match(line):
            end = n + 1
            while end < len(lines) and (_ITEM.match(lines[end]) or (lines[end].startswith("  ") and lines[end].strip())):
                end += 1
            out.append(_list(lines[n:end]))
            n = end
        elif line.startswith("> "):
            end = n
            while end < len(lines) and lines[end].startswith("> "):
                end += 1
            out.append('<table class="box" cellspacing="0" cellpadding="10" width="100%"><tr><td>' + inline(" ".join(x[2:] for x in lines[n:end])) + "</td></tr></table>")
            n = end
        else:
            end = n
            while end < len(lines) and lines[end].strip() and not re.match(r"#|```|> |\|", lines[end]) and not (end > n and _ITEM.match(lines[end])):
                end += 1
            end = max(end, n + 1)
            out.append(f"<p>{inline(' '.join(x.strip() for x in lines[n:end]))}</p>")
            n = end
    return "\n".join(out)


def style(t) -> str:
    """Colors of the theme (ui.theme.Tokens)."""
    return f"""
body {{ font-size: 14px; color: {t.fg}; }}
h1 {{ font-size: 25px; font-weight: 700; margin-top: 4px; margin-bottom: 8px; }}
h2 {{ font-size: 18px; font-weight: 700; margin-top: 26px; margin-bottom: 8px; }}
h3 {{ font-size: 15px; font-weight: 700; margin-top: 18px; margin-bottom: 6px; }}
p, li {{ line-height: 145%; }}
p {{ margin-top: 0; margin-bottom: 10px; }}
li {{ margin-bottom: 5px; }}
a {{ color: {t.fg}; text-decoration: underline; }}
pre {{ white-space: pre-wrap; }}
pre, .code {{ font-family: Consolas, 'DejaVu Sans Mono', Menlo, monospace; font-size: 12px; }}
.code {{ background-color: {t.surface_highest}; }}
.lead {{ font-size: 15px; color: {t.muted}; }}
.path, .path a {{ font-size: 12px; color: {t.muted}; text-decoration: none; }}
.note {{ color: {t.muted}; font-size: 13px; }}
.box {{ margin-top: 6px; margin-bottom: 12px; background-color: {t.surface_high}; }}
.grid {{ margin-top: 6px; margin-bottom: 14px; border-collapse: collapse; }}
.grid th {{ text-align: left; font-size: 12px; font-weight: 700; color: {t.muted}; border-bottom: 1px solid {t.outline}; }}
.grid td {{ border-bottom: 1px solid {t.outline_variant}; vertical-align: top; font-size: 13px; }}
"""
