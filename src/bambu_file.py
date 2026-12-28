"""``.gcode.3mf``: the package that Bambu Lab printers and Bambu Connect accept.

A ZIP archive around the G-code, with what the printer shows before it starts: time, weight,
filaments, picture. Nothing in it pretends to come from another slicer.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import zipfile
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import quoteattr

import app_info
import gcode_meta

SUFFIX = ".gcode.3mf"
# Generic filament codes of Bambu Lab, used when the tray does not give its own.
GENERIC = {"PLA": "GFL99", "PETG": "GFG99", "ABS": "GFB99", "ASA": "GFB98", "TPU": "GFU99", "PA": "GFN99", "PC": "GFC99", "PVA": "GFS99"}
_TYPES = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
 <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
 <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
 <Default Extension="png" ContentType="image/png"/>
 <Default Extension="gcode" ContentType="text/x.gcode"/>
</Types>"""
_REL = '<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n{}\n</Relationships>'
_MODEL = """<?xml version="1.0" encoding="UTF-8"?>
<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">
 <metadata name="Application">{}</metadata>
 <resources>
 </resources>
 <build/>
</model>"""
_EMPTY = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")


def head_of(path: Path, limit: int = 4_000_000) -> list[str]:
    """Comments before the first body, where the slicer describes the file."""
    out, read = [], 0
    with open(path, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            read += len(line)
            if line.startswith("; BODYSTART") or read > limit:
                break
            out.append(line.rstrip("\n"))
    return out


def filaments(path: Path) -> list[dict]:
    """[{filament (from 1), type, color, g}] of a G-code file made here, or one line for the others."""
    for line in head_of(path):
        if line.startswith("; filaments = "):
            try:
                found = json.loads(line[14:])
                return [{"filament": int(f["filament"]), "type": str(f["type"]), "color": str(f["color"]), "g": float(f["g"])} for f in found]
            except (ValueError, KeyError, TypeError):
                break
    meta = gcode_meta.analyze(Path(path))
    return [{"filament": 1, "type": meta.filament_type or "", "color": "", "g": meta.filament_g or 0.0}]


def machine_of(path: Path) -> str:
    """Printer written in the file (``printer_model``), or an empty text."""
    for line in head_of(path):
        if m := re.match(r";\s*printer_model\s*=\s*(.+)", line):
            return m[1].strip()
    return ""


def _pictures(head: list[str]) -> bytes:
    """The largest picture of the comments."""
    best, data, size = _EMPTY, None, 0
    for line in head:
        if m := re.match(r"; thumbnail begin (\d+)x\d+", line):
            data, now = [], int(m[1])
        elif line.startswith("; thumbnail end") and data is not None:
            if now > size:
                try:
                    best, size = base64.b64decode("".join(data), validate=True), now
                except ValueError:
                    pass
            data = None
        elif data is not None:
            data.append(line[1:].strip())
    return best


def write(target: Path, gcode: Path, codes: dict[int, str] | None = None) -> Path:
    """Packs a G-code file. ``codes``: filament code of the tray for each filament of the file (from 0)."""
    gcode, codes = Path(gcode), codes or {}
    head, meta = head_of(gcode), gcode_meta.analyze(gcode)
    text = gcode.read_text(encoding="utf-8", errors="replace")
    layers = sum(int(m) for m in re.findall(r"(?m)^; total layers? (?:count|number) ?[=:] ?(\d+)", text)[:1])
    layers = max(layers, max((int(m) for m in re.findall(r"(?m)^M73 L(\d+)", text)), default=0))
    seconds, used = round(meta.time_s or 0), filaments(gcode)
    model = next((m[1] for line in head if (m := re.match(r"; printer_model_id\s*=\s*(\S+)", line))), "")
    nozzle = next((m[1] for m in [re.search(r"(?m)^; nozzle_diameter\s*[=:]\s*([\d.]+)", text)] if m), "0.4")
    if "; HEADER_BLOCK_START" not in text:
        text = (f"; HEADER_BLOCK_START\n; {app_info.NAME} {app_info.VERSION}\n; total estimated time: {_clock(seconds)}\n; total layer number: {layers}\n"
                f"; HEADER_BLOCK_END\n; EXECUTABLE_BLOCK_START\n{text}; EXECUTABLE_BLOCK_END\n")
    raw = text.encode()
    rows = "\n".join(f'  <filament id="{f["filament"]}" tray_info_idx={quoteattr(codes.get(f["filament"] - 1) or GENERIC.get(f["type"], "GFL99"))} '
                     f'type={quoteattr(f["type"] or "PLA")} color={quoteattr(f["color"] or "#FFFFFF")} used_m="{f["g"] / 2.98:.2f}" used_g="{f["g"]:.2f}"/>' for f in used)
    info = [("index", "1"), ("printer_model_id", model), ("nozzle_diameters", nozzle), ("timelapse_type", "0"), ("prediction", str(seconds)),
            ("weight", f"{sum(f['g'] for f in used):.2f}"), ("outside", "false"), ("support_used", "false"), ("label_object_enabled", "false")]
    meta_rows = "\n".join(f"  <metadata key={quoteattr(k)} value={quoteattr(v)}/>" for k, v in info)
    plate = [("plater_id", "1"), ("plater_name", ""), ("locked", "false"), ("gcode_file", "Metadata/plate_1.gcode"), ("thumbnail_file", "Metadata/plate_1.png")]
    plate_rows = "\n".join(f"  <metadata key={quoteattr(k)} value={quoteattr(v)}/>" for k, v in plate)
    files = {
        "[Content_Types].xml": _TYPES,
        "_rels/.rels": _REL.format(' <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n'
                                   ' <Relationship Target="/Metadata/plate_1.png" Id="rel-2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/thumbnail"/>'),
        "3D/3dmodel.model": _MODEL.format(f"{app_info.NAME}-{app_info.VERSION}"),
        "Metadata/plate_1.png": _pictures(head),
        "Metadata/plate_1.gcode": raw,
        "Metadata/plate_1.gcode.md5": hashlib.md5(raw).hexdigest().upper(),
        "Metadata/_rels/model_settings.config.rels": _REL.format(' <Relationship Target="/Metadata/plate_1.gcode" Id="rel-1" Type="http://schemas.bambulab.com/package/2021/gcode"/>'),
        "Metadata/model_settings.config": f'<?xml version="1.0" encoding="UTF-8"?>\n<config>\n <plate>\n{plate_rows}\n </plate>\n</config>',
        "Metadata/slice_info.config": f'<?xml version="1.0" encoding="UTF-8"?>\n<config>\n <header>\n  <header_item key="X-BBL-Client-Type" value="slicer"/>\n'
                                      f'  <header_item key="X-BBL-Client-Version" value=""/>\n </header>\n <plate>\n{meta_rows}\n{rows}\n </plate>\n</config>'}
    target = Path(target)
    tmp = target.with_name(target.name + ".tmp")
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for name, data in files.items():
                z.writestr(name, data)
        tmp.replace(target)
    finally:
        tmp.unlink(missing_ok=True)
    return target


def _clock(seconds: int) -> str:
    h, s = divmod(seconds, 3600)
    return (f"{h}h " if h else "") + f"{s // 60}m {s % 60}s"


def connect_url(path: Path) -> str:
    """Address that opens the file in Bambu Connect, as documented by Bambu Lab."""
    path = Path(path).resolve()
    return f"bambu-connect://import-file?path={quote(str(path), safe='')}&name={quote(path.name.removesuffix(SUFFIX), safe='')}&version=1.0.0"
