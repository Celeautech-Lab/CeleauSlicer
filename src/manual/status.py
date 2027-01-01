"""What was really tried, and how. The one place to change after a test: every page says it, and the page ``status`` lists it."""

from __future__ import annotations

#: how a page was tested: (short, whole sentence, is it enough to rely on it?)
STATES = {
    "printed": ("Tested on a printer", "Printed on a real machine.", True),
    "computer": ("Tested on the computer", "Nothing to print here: checked by automatic tests.", True),
    "windows": ("Tested on Windows", "Tried by hand on Windows 11. The Linux and macOS versions were only checked by automatic tests, never on a real computer.", True),
    "ai": ("Partly tested", "Tried with Claude for desktop on Windows, from the request to the G-code. The start of a print: only on simulated printers. ChatGPT and Gemini: not tried.", False),
    "calculated": ("Never printed", "The G-code is checked by calculation (automatic tests), not on a machine.", False),
    "simulated": ("Not tested on a real printer", "Only tried with simulated printers.", False),
    "camera": ("Not tested with a real camera", "Only tried with made-up pictures and a simulated printer.", False),
    "parts": ("Not tested with printed parts", "The calculation is checked by automatic tests. No printed part was measured.", False),
    "bars": ("Not tested with real bars", "The statistics were compared with statsmodels and SciPy. No bar was printed nor broken.", False),
}

#: {page: "date, machine, material, what was printed"}: a page that is here is “Tested on a printer”.
PRINTED: dict[str, str] = {}

_SAME = {
    "computer": "window models settings-levels profiles planning celeau-file options command-line simplify foreign_settings measure only_changed background",
    "windows": "install use-plugins plugins",
    "ai": "assistant",
    "simulated": "connect spoolman print_queue true_times print_log skip_object after_print bed_mesh klipper_control scales",
    "camera": "bed_check",
    "parts": "weigh_parts shrinkage holes",
    "bars": "engineer experiments",
}
NONE = ("features", "safety", "problems", "status")             # nothing to test
PAGES = {page: state for state, pages in _SAME.items() for page in pages.split()}


def of(page: str) -> str:
    """State of a page; "" when there is nothing to test. What makes G-code is “never printed” until PRINTED says otherwise."""
    if page in PRINTED:
        return "printed"
    return "" if page in NONE or page.startswith("user_") else PAGES.get(page, "calculated")


def words(page: str) -> tuple[str, str, bool]:
    """(short, sentence, tested)."""
    state = of(page)
    if not state:
        return "", "", True
    short, long, good = STATES[state]
    return short, PRINTED.get(page) or long, good
