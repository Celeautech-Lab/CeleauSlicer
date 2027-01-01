# sequencer.py — Compose the final G-code from an execution plan.

"""
Rules:
  - Header  = everything before the BODYSTART tag of the first composed part.
  - Body    = everything strictly between BODYSTART and BODYEND (exclusive of tags).
  - Footer  = everything after the BODYEND tag of the LAST file.
  - The transition block is inserted after every body, including the final body, before BODYEND.
  - Single-material machine: temperatures/speeds come from the first file.
  - BODYSTART and BODYEND tags are added once, surrounding all bodies.

Options (all off by default, which gives exactly the output of version 1.x
for a transition without variables):
  - start_part:     resume a series at part N (1-based); the header is taken
                    from the file of part N.
  - end_part:       stop after part M (used to split a series into several
                    files); the footer is taken from the file of part M.
  - comments:       comment lines written before the header (traceability).
  - part_markers:   a comment ``; PART i/N - name - cycle c/C`` before each body.
  - progress_m117:  an ``M117 Part i/N`` display message before each body.
  - part_times:     seconds of each part of the series, transition included. The
                    progress written in the bodies (``M73 P R L``) then covers
                    the whole file instead of starting again at each part.

Transition variables, replaced for the part that was just printed:
  {PART_INDEX} {PART_COUNT} {PART_NAME} {CYCLE} {CYCLE_COUNT}
and, for the parts sliced by this application (stated in their comments):
  {RELEASE_TEMP} {PART_HEIGHT} {CONTACT_AREA} {PART_MASS}
Any other text between braces is left untouched.
"""

from __future__ import annotations

import hashlib
import os
import re
import tempfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

import app_info
import marking
from validator import BODYEND_TAG, BODYSTART_TAG

TRANSITION_VARIABLES = ("PART_INDEX", "PART_COUNT", "PART_NAME", "CYCLE", "CYCLE_COUNT")
# Values read in the comments of each file: variable -> comment key.
FILE_VARIABLES = {"RELEASE_TEMP": "release_temperature", "PART_HEIGHT": "part_height_mm",
                  "CONTACT_AREA": "contact_area_mm2", "PART_MASS": "filament used [g]"}


@dataclass
class GcodeParts:
    header: list[str]
    body: list[str]
    footer: list[str]


@dataclass
class ComposeOptions:
    start_part: int = 1
    end_part: int | None = None
    part_markers: bool = False
    progress_m117: bool = False
    comments: list[str] | None = None
    parts: list[int] | None = None      # only these part numbers (within start_part..end_part)
    pause_every: int = 0                # pause for a check after every N parts
    pause_gcode: str = "PAUSE"
    rewrite: Callable[[int, list[str]], list[str]] | None = None      # (part number, its body) -> body to write
    part_times: list[float] | None = None


def parse_parts(text: str, total: int) -> list[int]:
    """``37-100`` or ``3, 12, 40-45`` -> sorted part numbers; empty = every part."""
    text = text.replace("–", "-").replace(";", ",").strip()
    if not text:
        return list(range(1, total + 1))
    out: set[int] = set()
    for chunk in text.split(","):
        a, dash, b = (x.strip() for x in chunk.partition("-"))
        if not a.isdigit() or (dash and b and not b.isdigit()):
            raise ValueError(f"“{chunk.strip()}” is not a part number")
        first, last = int(a), int(b) if b else (total if dash else int(a))
        if not 1 <= first <= last <= total:
            raise ValueError(f"part numbers go from 1 to {total}")
        out.update(range(first, last + 1))
    return sorted(out)


def show_parts(numbers: list[int]) -> str:
    """Shortest text for part numbers: [1, 2, 3, 7] -> ``1-3, 7``."""
    runs: list[list[int]] = []
    for n in sorted(set(numbers)):
        if runs and n == runs[-1][1] + 1:
            runs[-1][1] = n
        else:
            runs.append([n, n])
    return ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in runs)


class Progress:
    """Turns the progress of each body into the progress of the whole file."""

    def __init__(self, times: list[float]):
        self.after = sum(times)             # still to print, this part included
        self.total, self.times = max(self.after, 1.0), list(times)
        self.layers = self._top = 0         # layers of the parts before; highest one of this part

    def next_part(self) -> None:
        self.after -= self.times.pop(0)
        self.layers += self._top
        self._top = 0

    def line(self, line: str) -> str:
        if not line.startswith("M73 "):
            return line
        code, sep, comment = line.partition(";")
        given = {w[0]: float(w[1:]) for w in code.split()[1:] if re.fullmatch(r"[PRQSL][\d.]+", w)}
        own, out = self.times[0], ["M73"]
        for percent, minutes in (("P", "R"), ("Q", "S")):       # normal mode, silent mode
            if percent in given or minutes in given:
                left = min(own, given[minutes] * 60) if minutes in given else own * (1 - given[percent] / 100)
                left += self.after - own
                out += [f"{percent}{100 * (1 - left / self.total):.0f}", f"{minutes}{left / 60:.0f}"]
        if "L" in given:
            self._top = max(self._top, int(given["L"]))
            out.append(f"L{self.layers + int(given['L'])}")
        return " ".join(out) + (f" {sep}{comment}" if sep else "")


class Cancelled(Exception):
    """Raised when a progress callback asks to stop writing."""


def _find_tag(lines: list[str], tag: str) -> int:
    """Find the line index of a tag."""
    for i, line in enumerate(lines):
        if line.strip() == tag:
            return i
    raise ValueError(f"tag '{tag}' not found")


def split_gcode(path: Path) -> GcodeParts:
    """
    Split a G-code file into header / body / footer.

    Header: lines before ; BODYSTART (exclusive)
    Body: lines between ; BODYSTART and ; BODYEND (exclusive of both tags)
    Footer: lines after ; BODYEND (exclusive)
    """
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()

    start_idx = _find_tag(lines, BODYSTART_TAG)
    end_idx = _find_tag(lines, BODYEND_TAG)

    return GcodeParts(
        header=lines[:start_idx],
        body=lines[start_idx + 1:end_idx],
        footer=lines[end_idx + 1:],
    )


def expand(plan) -> list[tuple[Path, int]]:
    """Every part of the plan in print order, as (file, cycle number)."""
    parts = []
    for cycle in range(1, plan.repetitions + 1):
        for item in plan.items:
            parts.extend((item.path, cycle) for _ in range(item.count))
    return parts


def count_parts(plan) -> int:
    """Total number of parts produced by the plan."""
    per_cycle = sum(item.count for item in plan.items)
    return per_cycle * plan.repetitions


def render_transition(template: str, **values) -> str:
    """Replace the known ``{VARIABLE}`` tokens; leave anything else as is."""
    out = template
    for name in TRANSITION_VARIABLES:
        token = "{" + name + "}"
        if token in out:
            out = out.replace(token, str(values[name]))
    return out


def file_values(parts: GcodeParts) -> dict[str, str]:
    """Values stated by the file itself (``; key = value`` comments)."""
    wanted = {comment: name for name, comment in FILE_VARIABLES.items()}
    out = {}
    for line in parts.header + parts.footer:
        if line.startswith(";") and "=" in line:
            key, _, value = line[1:].partition("=")
            if key.strip() in wanted:
                out[wanted[key.strip()]] = value.strip()
    if "," in out.get("PART_MASS", ""):             # one mass for each filament
        try:
            out["PART_MASS"] = f"{sum(map(float, out['PART_MASS'].split(','))):.2f}"
        except ValueError:
            del out["PART_MASS"]
    return out


def iter_lines(plan, transition: str, options: ComposeOptions | None = None,
               on_part: Callable[[int, int], None] | None = None) -> Iterator[str]:
    """Yield the output lines one by one (no newline characters)."""
    options = options or ComposeOptions()
    if not plan.items:
        raise ValueError("empty plan: no items to print")
    parts = expand(plan)
    if not parts:
        raise ValueError("no parts in plan: all occurrence counts are zero")
    total = len(parts)
    if not 1 <= options.start_part <= total:
        raise ValueError(f"start part must be between 1 and {total}")
    last = total if options.end_part is None else options.end_part
    if not options.start_part <= last <= total:
        raise ValueError(f"end part must be between {options.start_part} and {total}")
    numbers = [n for n in (options.parts if options.parts is not None else range(1, total + 1))
               if options.start_part <= n <= last]
    if not numbers:
        raise ValueError("no part selected")
    if numbers != sorted(set(numbers)):
        raise ValueError("part numbers must be in order, without duplicates")

    # Bodies of each distinct file are read once.
    bodies: dict[Path, list[str]] = {}
    values: dict[Path, dict[str, str]] = {}
    labels: dict[Path, dict | None] = {}
    needed = [name for name in FILE_VARIABLES if "{" + name + "}" in transition]
    for item in plan.items:
        if item.count > 0 and item.path not in bodies:
            split = split_gcode(item.path)
            bodies[item.path] = split.body
            labels[item.path] = marking.parse(split.header)
            values[item.path] = file_values(split) if needed else {}
            missing = [n for n in needed if n not in values[item.path]]
            if missing:
                raise ValueError(f"{item.path.name} does not state the value of "
                                 f"{', '.join('{' + n + '}' for n in missing)} used by the transition")
    header = split_gcode(parts[numbers[0] - 1][0]).header
    footer = split_gcode(parts[numbers[-1] - 1][0]).footer
    has_variables = bool(needed) or any("{" + v + "}" in transition for v in TRANSITION_VARIABLES)
    static_transition = transition.splitlines()
    if total == 1 and "<SET_" in transition:        # one part, no ejection described: it stays on the bed
        has_variables, static_transition = False, ["; one part: no transition"]

    for comment in options.comments or ():
        yield comment if comment.startswith(";") else "; " + comment
    yield from header
    yield BODYSTART_TAG
    # Pieces are numbered over the whole series: a part printed again keeps its number.
    clock = None
    if options.part_times is not None and len(numbers) > 1:
        clock = Progress([options.part_times[n - 1] for n in numbers])
        moving = {p for p, lines in bodies.items() if any(text.startswith("M73 ") for text in lines)}
    piece, piece_of = 1, []
    for path, _cycle in parts:
        piece_of.append(piece)
        piece += marking.pieces(labels.get(path))
    for done, number in enumerate(numbers, start=1):
        path, cycle = parts[number - 1]
        if options.part_markers:
            yield (f"; PART {number}/{total} - {path.name} - "
                   f"cycle {cycle}/{plan.repetitions}")
        if options.progress_m117:
            yield f"M117 Part {number}/{total}"
        body = options.rewrite(number, bodies[path]) if options.rewrite else bodies[path]
        yield from map(clock.line, body) if clock and path in moving else body
        if clock:
            clock.next_part()
        if labels[path]:
            yield from marking.gcode(labels[path], piece_of[number - 1])
        if has_variables:
            text = transition
            for name in needed:
                text = text.replace("{" + name + "}", values[path][name])
            yield from render_transition(
                text, PART_INDEX=number, PART_COUNT=total, PART_NAME=path.name,
                CYCLE=cycle, CYCLE_COUNT=plan.repetitions).splitlines()
        else:
            yield from static_transition
        if options.pause_every and number % options.pause_every == 0 and number != numbers[-1]:
            yield f"; quality check after part {number}"
            yield from options.pause_gcode.splitlines()
        if on_part is not None:
            on_part(done, len(numbers))
    yield BODYEND_TAG
    yield from footer


def compose(plan, transition: str, options: ComposeOptions | None = None) -> str:
    """Build the full G-code string (kept for small series and tests)."""
    return "\n".join(iter_lines(plan, transition, options)) + "\n"


def counted_layers(path: Path) -> int:
    """Layers of the body when it tells them to the printer (``M73 L``), else 0."""
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            return max((int(line[5:].split()[0]) for line in handle if line.startswith("M73 L") and line[5:6].isdigit()), default=0)
    except (OSError, ValueError):
        return 0


def write_gcode(target: Path, plan, transition: str,
                options: ComposeOptions | None = None,
                progress: Callable[[int, int], bool | None] | None = None) -> int:
    """Stream the composed G-code to ``target``; return the number of parts.

    The file is written to a temporary file in the same folder and renamed at
    the end, so ``target`` is never left half written. ``progress(done,
    total)`` is called after every part; returning False cancels (raises
    ``Cancelled``) and removes the temporary file.
    """
    target = Path(target)
    written = 0

    def on_part(done: int, total: int) -> None:
        nonlocal written
        written = done
        if progress is not None and progress(done, total) is False:
            raise Cancelled()

    fd, tmp = tempfile.mkstemp(prefix=".psg-", suffix=".tmp", dir=target.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            buffer: list[str] = []
            for line in iter_lines(plan, transition, options, on_part):
                buffer.append(line)
                if len(buffer) >= 4096:
                    handle.write("\n".join(buffer) + "\n")
                    buffer.clear()
            if buffer:
                handle.write("\n".join(buffer) + "\n")
        os.replace(tmp, target)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return written


def write_series(targets: list[Path], ranges: list[tuple[int, int]], plan, transition: str,
                 base: ComposeOptions,
                 comments_for: Callable[[int, int, ComposeOptions], list[str]] | None = None,
                 progress: Callable[[int, int], bool | None] | None = None,
                 ends: list[list[int]] | None = None) -> list[Path]:
    """Write one file per (first, last) part range, all or nothing.

    Every file is written to a temporary name first; the targets are only
    replaced once all of them are complete, so a cancel or an error leaves
    the folder as it was. ``progress(done, total)`` counts parts over all files.
    ``ends`` receives, for each file, the position (bytes) after each part.
    """
    if len(targets) != len(ranges) or not targets:
        raise ValueError("one target per part range is required")
    wanted = set(base.parts) if base.parts is not None else None

    def size(first: int, last: int) -> int:
        return sum(1 for n in range(first, last + 1) if wanted is None or n in wanted)
    total = sum(size(*r) for r in ranges)
    done_before = 0
    temps: list[tuple[str, Path]] = []
    try:
        for index, ((first, last), target) in enumerate(zip(ranges, targets), start=1):
            opts = ComposeOptions(start_part=first, end_part=last,
                                  part_markers=base.part_markers,
                                  progress_m117=base.progress_m117, parts=base.parts,
                                  pause_every=base.pause_every, pause_gcode=base.pause_gcode, part_times=base.part_times, rewrite=base.rewrite)
            if comments_for is not None:
                opts.comments = comments_for(index, len(targets), opts)

            buffer: list[str] = []
            places: list[int] = []

            def on_part(done: int, _count: int, offset=done_before, buffer=buffer, places=places) -> None:
                handle.write("\n".join(buffer) + "\n")
                buffer.clear()
                places.append(handle.tell())
                if progress is not None and progress(offset + done, total) is False:
                    raise Cancelled()

            fd, tmp = tempfile.mkstemp(prefix=".psg-", suffix=".tmp", dir=Path(target).parent)
            temps.append((tmp, Path(target)))
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                for line in iter_lines(plan, transition, opts, on_part):
                    buffer.append(line)
                    if len(buffer) >= 4096:
                        handle.write("\n".join(buffer) + "\n")
                        buffer.clear()
                if buffer:
                    handle.write("\n".join(buffer) + "\n")
            if ends is not None:
                ends.append(places)
            done_before += size(first, last)
        for tmp, target in temps:
            os.replace(tmp, target)
    except BaseException:
        for tmp, _target in temps:
            try:
                os.unlink(tmp)
            except OSError:
                pass
        raise
    return [t for _tmp, t in temps]


def file_digest(path: Path) -> str:
    """First 16 hex digits of the SHA-256 of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def traceability_lines(plan, transition: str, preset: str, options: ComposeOptions,
                       version: str, file_index: int = 1, file_count: int = 1,
                       generated: str | None = None) -> list[str]:
    """Comment block describing how a file was produced.

    File names and SHA-256 digests only: no folder path, no user data.
    """
    total = count_parts(plan)
    last = options.end_part or total
    lines = [
        f"; {app_info.NAME} {version}",
        f"; generated: {generated}" if generated else None,
        f"; output file: {file_index}/{file_count}, parts {options.start_part}-{last} of {total}",
        f"; selected parts: {show_parts(options.parts)}" if options.parts is not None else None,
        f"; cycles: {plan.repetitions}",
        f"; transition preset: {preset} (sha256 "
        f"{hashlib.sha256(transition.encode('utf-8')).hexdigest()[:16]})",
        f"; options: part_markers={options.part_markers} progress_m117={options.progress_m117}",
    ]
    seen = set()
    for item in plan.items:
        if item.count > 0 and item.path not in seen:
            seen.add(item.path)
            lines.append(f"; source: {item.path.name} x{item.count} per cycle "
                         f"sha256 {file_digest(item.path)}")
    lines.append("; ----")
    return [line for line in lines if line]
