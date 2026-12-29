"""
main.py — Entry point.
GUI → tag validation → sequence composition → file export.

Usage:
  (no argument)  open the interface
  check ...      command line, see ``cli.py`` or ``check --help``
  generate ...   command line, see ``cli.py`` or ``generate --help``
  slice, build   slice models, or compose a .celeau series
  mcp            local server for an AI (Model Context Protocol), see assistant/bridge.py
  --version      print the version and exit
  --no-plugins   start without the plugins of other people
  --plugin FILE  try a plugin (a .py file or a folder) without installing it
  --self-test    build the window off screen and exit (used by CI on the
                 packaged binaries to check that Qt and the assets load)
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

_SRC = str(Path(__file__).resolve().parent)
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

import app_info  # noqa: E402
import resources  # noqa: E402


def _self_test() -> int:
    from PySide6.QtCore import QTimer

    from gui import create_app

    app, window = create_app([sys.argv[0]])
    window.show()
    import extras
    import plugins
    from slicer import engine, mesh_io

    engine.library()                         # the native engine must load
    for ext in plugins.ALL.values():         # with --plugin: what a plugin needs must be in the package
        if ext.trial and (ext.error or not ext.loaded):
            print(f"{ext.info.id}: {ext.error}")
            return 1
    import manual
    for language in ("en", "fr"):            # the documentation and its pictures must be in the package
        pages = manual.pages(language)
        if missing := [i for i, p in pages.items() if not p.body]:
            print(f"documentation ({language}): {', '.join(missing)}")
            return 1
    if not (resources.bundle_root() / "media" / "prepare.png").is_file():
        print("documentation: no pictures")
        return 1
    for index in range(window.stack.count()):
        window.show_page(index)
        app.processEvents()
    from PySide6.QtNetwork import QSslSocket
    if not QSslSocket.supportsSsl():         # to look for a new version
        print("no secure connection in the package")
        return 1
    QTimer.singleShot(200, app.quit)
    app.exec()
    print(f"{app_info.NAME} {app_info.VERSION}: self-test OK, STEP import {'available' if mesh_io.step_available() else 'missing'}, {len(extras.ALL)} features, {sum(map(extras.is_plugin, extras.ALL))} of them plugins")
    return 0


def main() -> int:
    args = sys.argv[1:]
    if args and args[0] in ("check", "generate", "sheet", "slice", "build", "-h", "--help"):
        import cli

        cli.attach_windows_console()
        return cli.run(args)
    if args and args[0] == "mcp":
        from assistant import bridge

        return bridge.serve()
    if "--version" in args:
        print(f"{app_info.NAME} {app_info.VERSION}")
        return 0
    if "--no-plugins" in args:
        os.environ["CELEAUSLICER_NO_PLUGINS"] = "asked"
    if "--plugin" in args and (at := args.index("--plugin")) + 1 < len(args):
        os.environ["CELEAUSLICER_TRY_PLUGIN"] = str(Path(args[at + 1]).resolve())
        del args[at:at + 2]
    if "--self-test" in args:
        return _self_test()

    from gui import run_gui

    plan, output_path = run_gui([Path(a) for a in args if not a.startswith("-")])
    if plan is None:
        print("No sequence generated.")
        return 0

    print("Last generated sequence:")
    print(f"  Mode: {plan.mode}")
    print(f"  Series repetitions: {plan.repetitions}")
    print("  Items (selected order):")
    for item in plan.items:
        print(f"    - {item.path.name} x{item.count}")
    paths = output_path if isinstance(output_path, list) else [output_path]
    for path in paths:
        print(f"  Output file: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
