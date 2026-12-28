"""Part numbers printed in relief on the top of the parts of a series.

The slicer finds a flat place and states it in the file (``; part_label = {json}``);
the sequencer then writes a different number on every piece, whatever the order.
"""

from __future__ import annotations

import json
import math

LABEL_KEY = "part_label"
# Strokes on a grid 0.5 wide and 1 high, origin at the bottom left.
_DIGITS = {
    "0": [[(0, 0), (.5, 0), (.5, 1), (0, 1), (0, 0)]],
    "1": [[(.1, .75), (.3, 1), (.3, 0)]],
    "2": [[(0, 1), (.5, 1), (.5, .5), (0, .5), (0, 0), (.5, 0)]],
    "3": [[(0, 1), (.5, 1), (.5, 0), (0, 0)], [(.05, .5), (.5, .5)]],
    "4": [[(0, 1), (0, .45), (.5, .45)], [(.4, .8), (.4, 0)]],
    "5": [[(.5, 1), (0, 1), (0, .55), (.5, .55), (.5, 0), (0, 0)]],
    "6": [[(.5, 1), (0, 1), (0, 0), (.5, 0), (.5, .5), (0, .5)]],
    "7": [[(0, 1), (.5, 1), (.2, 0)]],
    "8": [[(0, 0), (.5, 0), (.5, 1), (0, 1), (0, 0)], [(.05, .5), (.45, .5)]],
    "9": [[(.5, .5), (0, .5), (0, 1), (.5, 1), (.5, 0), (0, 0)]],
}
PITCH = 0.75            # distance between two digits, for a height of 1


def text_width(digits: int, size: float) -> float:
    return (PITCH * (digits - 1) + 0.5) * size


def parse(lines: list[str]) -> dict | None:
    """Label stated in the header of a file, or None."""
    for line in lines:
        if line.startswith(f"; {LABEL_KEY} = "):
            data = json.loads(line.split("=", 1)[1])
            return data if data.get("marks") else None
    return None


def pieces(label: dict | None) -> int:
    return len(label["marks"]) if label else 0


def gcode(label: dict, first: int) -> list[str]:
    """Lines that write first, first + 1... on the pieces of one plate.

    Starts and ends like a body: absolute XYZ, relative E, filament retracted.
    """
    size, h, w = label["size"], label["h"], label["w"]
    area = (w - h) * h + math.pi * h * h / 4 if w > h else math.pi * w * h / 4
    per_mm = area * label["flow"] / (math.pi * label["filament"] ** 2 / 4)
    top, ret = label["z"], label["retract"]
    out = [";LAYER_CHANGE", f";Z:{top + h:.3f}", f";HEIGHT:{h:g}", ";TYPE:Gap fill", f";WIDTH:{w:g}", "M106 S255",
           f"G0 Z{top + 2:.3f} F600"]
    for layer in (1, 2):
        z = top + h * layer
        for n, (x, y) in enumerate(label["marks"]):
            text = str(first + n)
            if len(text) > label["digits"]:
                raise ValueError(f"the flat place of the part is too small for the number {text}: "
                                 "lower the size of the part numbers")
            x0 = x - text_width(len(text), size) / 2
            for k, char in enumerate(text):
                for stroke in _DIGITS[char]:
                    pts = [(x0 + (k * PITCH + px) * size, y + (py - 0.5) * size) for px, py in stroke]
                    out += [f"G0 X{pts[0][0]:.3f} Y{pts[0][1]:.3f} F{label['travel'] * 60:.0f}", f"G0 Z{z:.3f} F600"]
                    if ret:
                        out.append(f"G1 E{ret:g} F{label['v_retract'] * 60:.0f}")
                    for a, b in zip(pts, pts[1:]):
                        out.append(f"G1 X{b[0]:.3f} Y{b[1]:.3f} E{math.dist(a, b) * per_mm:.5f} F{label['speed'] * 60:.0f}")
                    if ret:
                        out.append(f"G1 E-{ret:g} F{label['v_retract'] * 60:.0f}")
                    out.append(f"G0 Z{top + 2 * h + 0.6:.3f} F600")
    return out + ["M107"]
