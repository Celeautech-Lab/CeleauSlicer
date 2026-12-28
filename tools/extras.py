#!/usr/bin/env python3
"""The features of src/extras: lists them, or removes one.

  python tools/extras.py                 name, what each one does, who asks for it
  python tools/extras.py --remove NAME   deletes its module, its test and its pages of the help; its code in the engine, if any, then does nothing
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import extras  # noqa: E402


if __name__ == "__main__":
    if sys.argv[1:2] == ["--remove"]:
        name = sys.argv[2]
        if name not in extras.ALL:
            sys.exit(f"unknown feature: {name} (known: {', '.join(extras.ALL)})")
        for path in (ROOT / "src" / "extras" / f"{name}.py", ROOT / "tests" / f"test_extra_{name}.py", *(ROOT / "docs" / lang / f"{name}.md" for lang in ("en", "fr"))):
            path.unlink(missing_ok=True)
        print(f"{name} removed. Its settings are not in the interface any more; what it added to the engine does nothing without them.")
        links = [p.relative_to(ROOT).as_posix() for p in sorted((ROOT / "docs").glob("*/*.md")) if f"({name}.md" in p.read_text(encoding="utf-8") or name in p.read_text(encoding="utf-8").partition("<!-- see: ")[2].partition(" -->")[0].split()]
        print("Then: python tools/docs.py" + (f". Pages that still point to it: {', '.join(links)}" if links else ""))
    else:
        group = None
        for name, m in sorted(extras.ALL.items(), key=lambda e: list(extras.GROUPS).index(e[1].GROUP)):
            if m.GROUP != group:
                group = m.GROUP
                print(f"== {extras.GROUPS[group]}\n")
            print(f"{name}{'  (plugin)' if extras.is_plugin(name) else ''}\n    {m.TITLE}\n    {m.TIP}\n    Asked: {m.ASKED}")
            keys = sorted(extras.setting_keys(name))
            print(f"    Settings: {', '.join(keys)}\n" if keys else "")
