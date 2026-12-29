#!/usr/bin/env python3
"""Installs the disk image as a user would, then opens a model with the application: python tools/check_mac.py IMAGE.dmg [FOLDER]

For the Mac of the CI: it writes in /Applications and in the settings of the user. FOLDER receives pictures of the screen: the
first opening, then a model given by the Finder, then its slices. The G-code of a cube is made by the command line of the package.
"""
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools")]
APP = Path("/Applications/CeleauSlicer.app")
PROGRAM = APP / "Contents" / "MacOS" / "CeleauSlicer"
SIZES = {"bed_x": 220, "bed_y": 220, "bed_z": 250, "nozzle_diameter": 0.4}


def run(*args, **more):
    print("$", *args, flush=True)
    return subprocess.run([str(a) for a in args], check=True, **more)


def install(image: Path) -> None:
    shutil.rmtree(APP, ignore_errors=True)
    with tempfile.TemporaryDirectory() as tmp:
        run("hdiutil", "attach", "-nobrowse", "-readonly", "-mountpoint", tmp, image)
        try:
            assert os.readlink(Path(tmp) / "Applications") == "/Applications"
            run("ditto", Path(tmp) / APP.name, APP)
        finally:
            run("hdiutil", "detach", "-force", tmp)
    run("codesign", "--verify", "--deep", "--strict", APP)
    info = plistlib.loads((APP / "Contents" / "Info.plist").read_bytes())
    print({k: info.get(k) for k in ("CFBundleShortVersionString", "LSMinimumSystemVersion", "NSLocalNetworkUsageDescription")})


def cube(path: Path, a: float = 20) -> Path:
    """An ASCII STL."""
    c = [(x, y, z) for x in (0, a) for y in (0, a) for z in (0, a)]
    faces = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
    rows = "".join("facet normal 0 0 0\nouter loop\n" + "".join("vertex {} {} {}\n".format(*c[i]) for i in f) + "endloop\nendfacet\n" for f in faces)
    path.write_text(f"solid cube\n{rows}endsolid cube\n")
    return path


def running() -> bool:
    return subprocess.run(["pgrep", "-f", str(PROGRAM)], capture_output=True).returncode == 0


def look(folder: Path, tmp: Path) -> None:
    """The real window, not off screen. Nothing is judged here except that the application stays open: look at the pictures."""
    import settings
    from slicer import profiles
    log = open(folder / "messages.txt", "w")

    def picture(name: str, wait: float) -> None:
        time.sleep(wait)
        assert running(), f"the application is closed: {name}"
        run("screencapture", "-x", folder / f"{name}.png")

    def close() -> None:
        subprocess.run(["pkill", "-f", str(PROGRAM)])
        time.sleep(3)
    settings.settings_path().unlink(missing_ok=True)
    subprocess.Popen([PROGRAM], stdout=log, stderr=log)
    picture("1-first-opening", 25)
    close()
    settings.save_options(welcomed=True)
    profiles.save("printer", "Check", profiles.printer("klipper", "direct", **SIZES))
    run("open", "--stdout", folder / "messages.txt", "--stderr", folder / "messages.txt", "-a", APP, cube(tmp / "cube.stl"))
    picture("2-model-from-the-finder", 25)
    keys = subprocess.run(["osascript", "-e", 'tell application "CeleauSlicer" to activate', "-e", "delay 1",
                           "-e", 'tell application "System Events" to keystroke "r" using command down'], capture_output=True, text=True)
    print("Cmd+R:", keys.returncode, keys.stderr.strip())
    picture("3-sliced", 12)
    close()


def main(image: Path, folder: Path | None) -> int:
    install(image)
    off = {**os.environ, "QT_QPA_PLATFORM": "offscreen"}
    run(PROGRAM, "--self-test", env=off)
    run(PROGRAM, "--plugin", ROOT / "tools" / "check_plugin.py", "--self-test", env=off)
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "cube.gcode"
        run(PROGRAM, "slice", cube(Path(tmp) / "cube.stl"), "-o", out, "--firmware", "klipper", *(a for k, v in SIZES.items() for a in ("--set", f"{k}={v}")))
        print(f"G-code of a cube: {out.stat().st_size} bytes")
        if folder:
            folder.mkdir(parents=True, exist_ok=True)
            shutil.copy(out, folder)
            look(folder, Path(tmp))
    return 0


if __name__ == "__main__":
    if sys.platform != "darwin" or len(sys.argv) < 2:
        sys.exit(__doc__)
    raise SystemExit(main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else None))
