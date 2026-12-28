#!/usr/bin/env python3
"""Writes docs/CeleauSlicer-context.md, the file to give to an AI. Its text is in src/assistant/guide.py."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from assistant import clients  # noqa: E402

if __name__ == "__main__":
    (ROOT / "docs").mkdir(exist_ok=True)
    print(clients.write_context(ROOT / "docs" / "CeleauSlicer-context.md").relative_to(ROOT))
