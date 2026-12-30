#!/usr/bin/env python3
"""Build the application with PyInstaller on Windows, Linux, or macOS.

Run from the repository root after installing the dependencies::

    python -m pip install -r requirements.txt -r requirements-build.txt
    python build_exe.py

The C++ engine is compiled first (CMake and a C++17 compiler are needed).
Every platform gets a folder build (PyInstaller "onedir"), not a single
self-extracting file: the Qt libraries stay separate files that a user can
replace with a modified build, as the LGPL expects (see
assets/licenses/THIRD_PARTY_NOTICES.txt). The folder is then archived:

* Windows: dist/CeleauSlicer/ (CeleauSlicer.exe + _internal/), not archived:
  the CI makes the installer from it (installer/celeauslicer.iss)
* Linux:   dist/CeleauSlicer-Linux-x64.tar.gz
  (CeleauSlicer/CeleauSlicer + _internal/)
* macOS:   dist/CeleauSlicer-macOS-AppleSilicon.dmg
  (CeleauSlicer.app, to drag to the Applications folder beside it)

The license, the third-party notices and their full texts are inside every
build (shown in Settings > About) and, on Windows and Linux, also copied next
to the executable. Build on the target OS: this is not a cross-compiler.
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import pkgutil
import plistlib
import re
import shutil
import subprocess
import sys
import tarfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
ENTRY_POINT = SRC / "main.py"
SETTINGS = SRC / "settings.json"
ASSETS = ROOT / "assets"
LICENSES = ASSETS / "licenses"
LICENSE = ROOT / "LICENSE"
APP_ICON = ASSETS / "icon" / "app_icon.png"
WINDOWS_ICON = ASSETS / "icon" / "app_icon.ico"          # the small sizes have their own drawing
DIST = ROOT / "dist"
BUILD = ROOT / "build"
APP_NAME = "CeleauSlicer"
BUNDLE_ID = "com.celeautech.celeauslicer"
OLDEST_MACOS = "15.0"            # the oldest one of the CI, where the package is tried; the libraries ask for 14.4


def default_asset() -> str:
    if sys.platform == "win32":
        return ""                                # a folder, for the installer
    if sys.platform == "darwin":
        return "CeleauSlicer-macOS-AppleSilicon.dmg"
    return "CeleauSlicer-Linux-x64.tar.gz"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--asset", default=default_asset(),
                        help="Archive name (defaults to the current platform's).")
    return parser.parse_args()


def extras_modules() -> list[str]:
    return [f"extras.{p.stem}" for p in sorted((SRC / "extras").glob("*.py")) if p.stem != "__init__"]


# Python can be linked to these libraries of the system, which are under the GPL: a program that carries them would have to be under the GPL too.
GPL_MODULES = ("readline", "_gdbm", "_dbm", "dbm.gnu", "dbm.ndbm")
GPL_LIBRARIES = re.compile(r"(lib)?(readline|history|gdbm|jbig|x26[45]|fftw|gsl|poppler|cgal|gmp|mpfr)", re.I)
# Linux: libraries of the desktop under the LGPL, that the system has anyway. Theirs is used, and Qt draws its own windows to open a file.
SYSTEM_ONLY = re.compile(r"lib(gtk|gdk|gdk_pixbuf|atk|atspi|pango|cairo|thai|fribidi|glib|gobject|gio|gmodule|gthread|systemd|gcrypt|gpg-error|mount|blkid|selinux|keyutils)[-_.\d]|libqgtk3\.so")
# Linux: what is taken from the system and carried, with its license. A library that is not here stops the build.
CARRIED = {
    r"libX11(-xcb)?|libxcb(-[a-z-]+)?|libxkbcommon(-x11)?|libgbm|libexpat|libffi|libfontconfig|libcom_err|libbrotli(common|dec)": "MIT or similar",
    r"libkrb5(support)?|libk5crypto|libgssapi_krb5": "MIT (Kerberos)", r"libncursesw|libpanelw|libtinfo": "MIT-X11 (ncurses)", r"libuuid|libzstd": "BSD-3-Clause",
    r"libdbus-1": "AFL-2.1 (also offered under the GPL-2.0-or-later: the AFL is chosen)", r"libfreetype": "FreeType License (also offered under the GPL-2.0: the FTL is chosen)",
    r"libcrypto|libssl": "Apache-2.0 (OpenSSL)", r"libgcc_s|libstdc\+\+": "GPL-3.0-or-later with the GCC Runtime Library Exception 3.1", r"libpng16": "libpng", r"libz": "zlib",
    r"libbz2": "bzip2", r"liblzma": "public domain, 0BSD", r"libsqlite3": "public domain", r"libpython3\.\d+": "PSF-2.0", r"libceleau_engine": "CeleauSlicer",
}


def standard_modules() -> list[str]:
    """The whole standard library, for the plugins: PyInstaller only takes what the application imports itself."""
    out, leave = [], {"tkinter", "turtle", "turtledemo", "idlelib", "test", "lib2to3", "ensurepip", "venv", "antigravity", "this", "pydoc_data", "distutils", "msilib"}
    for name in sorted(sys.stdlib_module_names - leave):
        spec = None if name.startswith("_") else importlib.util.find_spec(name)
        if spec is None:
            continue
        if name not in GPL_MODULES:
            out.append(name)
        for place in spec.submodule_search_locations or []:
            out += [m.name for m in pkgutil.walk_packages([place], f"{name}.", onerror=lambda _n: None) if m.name not in GPL_MODULES and not re.search(r"\.(tests?|__main__|idle_test)(\.|$)", m.name)]
    return out


def _check_content(executable: Path, folder: Path) -> None:
    """What is imported without being named is easily forgotten: the archive is opened to look for it."""
    from PyInstaller.archive.readers import CArchiveReader
    archive = CArchiveReader(str(executable))
    inside = archive.open_embedded_archive(next(k for k in archive.toc if k.startswith("PYZ"))).toc
    missing = [m for m in (*extras_modules(), "celeau_plugin", "xml.etree.ElementTree", "statistics", "http.server") if m not in inside]
    qt = {m for p in SRC.rglob("*.py") for m in re.findall(r"from PySide6\.(Qt\w+) import", p.read_text(encoding="utf-8"))}
    files = {p.name.split(".")[0] for p in folder.rglob("Qt*")}
    missing += [f"PySide6.{m}" for m in sorted(qt) if m not in files]
    if missing:
        raise RuntimeError(f"missing from the build: {', '.join(missing)}")
    print(f"{len(extras_modules())} modules of src/extras and {len(qt)} of Qt found in the build")


def _native(folder: Path) -> list[Path]:
    return [p for p in folder.rglob("*") if p.is_file() and not p.is_symlink() and re.search(r"\.(so|dll|pyd|dylib)(\.|$)", p.name, re.I)]


def _forbid_gpl(folder: Path) -> None:
    bad = sorted({p.name for p in _native(folder) if GPL_LIBRARIES.match(p.name) and not (sys.platform == "darwin" and p.name.startswith("readline."))})     # libedit there
    if bad:
        raise RuntimeError(f"under the GPL, not to be carried: {', '.join(bad)}")


def _system_libraries(folder: Path) -> None:
    """Linux: leaves to the system what SYSTEM_ONLY names and what only served it, then writes the license of each one that stays."""
    inside = folder / "_internal"
    needed = {p: set(re.findall(r"NEEDED.*\[(.+)\]", subprocess.run(["readelf", "-d", str(p)], capture_output=True, text=True, check=True).stdout)) for p in _native(folder)}
    leave = {p for p in needed if SYSTEM_ONLY.match(p.name)}
    while more := {p for p in needed if p not in leave and p.parent == inside and not re.match("libceleau|libpython", p.name)
                   and p.name not in set().union(*(v for q, v in needed.items() if q not in leave))}:
        leave |= more
    for path in leave:
        path.unlink()
    rows, unknown = [], []
    for path in sorted(p for p in needed if p not in leave and p.parent == inside):
        said = next((v for k, v in CARRIED.items() if re.match(rf"({k})\.so", path.name)), None)
        rows.append(f"{path.name}: {said}")
        if said is None:
            unknown.append(path.name)
    if unknown:
        raise RuntimeError(f"no known license, see CARRIED: {', '.join(unknown)}")
    target = folder / "licenses" / "linux"
    target.mkdir(parents=True, exist_ok=True)
    packages = set()
    for path in (p for p in needed if p not in leave and p.parent == inside):
        for place in ("/usr/lib/x86_64-linux-gnu", "/lib/x86_64-linux-gnu"):
            found = subprocess.run(["dpkg", "-S", f"{place}/{path.name}"], capture_output=True, text=True).stdout
            packages |= {line.split(":")[0] for line in found.splitlines() if ": " in line and not line.startswith("diversion")}
    for package in sorted(packages):
        notice = Path("/usr/share/doc") / package / "copyright"
        if notice.is_file():
            shutil.copyfile(notice, target / f"{package}.txt")
    (target / "LIST.txt").write_text("Libraries of the build system (Ubuntu 24.04) carried in _internal, and the license under which each one is used.\n"
                                     "Their source: https://packages.ubuntu.com/source/noble/ and https://launchpad.net/ubuntu/+source/\n\n" + "\n".join(rows) + "\n", encoding="utf-8")
    print(f"{len(leave)} libraries left to the system, {len(rows)} carried, {len(packages)} notices")


def _copy_notices(folder: Path) -> None:
    """LICENSE and third-party notices next to the executable."""
    shutil.copy2(LICENSE, folder / "LICENSE.txt")
    target = folder / "licenses"
    target.mkdir(exist_ok=True)
    for path in LICENSES.glob("*.txt"):
        shutil.copy2(path, target / path.name)


def _finish_app(app: Path) -> None:
    """What macOS wants to know: version, the files that it opens, why it talks to the local network. Then signed again, without an identity."""
    sys.path.insert(0, str(SRC))
    import app_info
    place = app / "Contents" / "Info.plist"
    info = plistlib.loads(place.read_bytes())
    info |= {
        "CFBundleShortVersionString": app_info.VERSION, "CFBundleVersion": app_info.VERSION, "NSHumanReadableCopyright": app_info.COPYRIGHT,
        "LSMinimumSystemVersion": OLDEST_MACOS, "LSApplicationCategoryType": "public.app-category.graphics-design",
        "CFBundleDevelopmentRegion": "en", "CFBundleLocalizations": ["en", "fr"],
        "NSLocalNetworkUsageDescription": "To send your prints to your own 3D printers and follow them.",
        "UTExportedTypeDeclarations": [{"UTTypeIdentifier": f"{BUNDLE_ID}.series", "UTTypeDescription": "CeleauSlicer series", "UTTypeConformsTo": ["public.data"],
                                        "UTTypeTagSpecification": {"public.filename-extension": ["celeau"]}}],
        "CFBundleDocumentTypes": [
            {"CFBundleTypeName": "CeleauSlicer series", "CFBundleTypeRole": "Editor", "LSHandlerRank": "Owner", "LSItemContentTypes": [f"{BUNDLE_ID}.series"]},
            {"CFBundleTypeName": "3D model", "CFBundleTypeRole": "Viewer", "LSHandlerRank": "Alternate", "CFBundleTypeExtensions": ["stl", "3mf", "obj", "step", "stp"]}],
    }
    place.write_bytes(plistlib.dumps(info))
    subprocess.run(["codesign", "--force", "--deep", "--sign", "-", str(app)], check=True)


def _disk_image(app: Path, archive: Path) -> None:
    """The usual window of a Mac: the application, and the Applications folder to drag it to."""
    folder = BUILD / "image"
    folder.mkdir(parents=True)
    subprocess.run(["ditto", str(app), str(folder / app.name)], check=True)       # keeps its symbolic links
    (folder / "Applications").symlink_to("/Applications")
    for left in (3, 2, 1, 0):                    # "Resource busy" when the disk is being indexed
        if subprocess.run(["hdiutil", "create", "-volname", APP_NAME, "-srcfolder", str(folder), "-ov", "-format", "UDZO", str(archive)]).returncode == 0:
            return
        if left:
            time.sleep(10)
    raise RuntimeError("the disk image was not made")


def build(asset: str) -> Path:
    for required in (ENTRY_POINT, SETTINGS, APP_ICON, WINDOWS_ICON, LICENSE, LICENSES / "THIRD_PARTY_NOTICES.txt"):
        if not required.is_file():
            raise FileNotFoundError(f"Missing file: {required}")

    subprocess.run([sys.executable, str(ROOT / "build_engine.py")], check=True)
    names = {"win32": "celeau_engine.dll", "darwin": "libceleau_engine.dylib"}
    engine = next((ROOT / "engine" / "build").rglob(names.get(sys.platform, "libceleau_engine.so")), None)
    if engine is None:
        raise FileNotFoundError("the engine was not built")
    is_macos = sys.platform == "darwin"
    is_windows = sys.platform == "win32"
    sep = os.pathsep  # ';' on Windows, ':' elsewhere.

    command = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--windowed", "--onedir",
        "--name", APP_NAME,
        "--paths", str(SRC),
        "--add-data", f"{SETTINGS}{sep}.",
        "--add-data", f"{ASSETS}{sep}assets",
        *(a for name in ("docs/en", "docs/fr", "media") for a in ("--add-data", f"{ROOT / name}{sep}{name}")),      # the Help page
        "--add-data", f"{LICENSE}{sep}.",
        "--add-binary", f"{engine}{sep}.",
        "--hidden-import", "OCP.STEPControl",
        "--copy-metadata", "cadquery-ocp-novtk",         # the licenses of all that it carries
        "--hidden-import", "OpenGL.platform.egl",
        *(a for name in (*extras_modules(), *standard_modules()) for a in ("--hidden-import", name)),       # found by their place, never named
        *(a for name in ("tkinter", *GPL_MODULES) for a in ("--exclude-module", name)),
    ]
    if is_windows or is_macos:
        command += ["--icon", str(WINDOWS_ICON if is_windows else APP_ICON)]  # The PNG is converted by Pillow.
    if is_macos:
        command += ["--osx-bundle-identifier", BUNDLE_ID]
    command.append(str(ENTRY_POINT))
    subprocess.run(command, cwd=ROOT, check=True)

    archive = DIST / asset
    if is_macos:
        app_bundle = DIST / f"{APP_NAME}.app"
        if not app_bundle.is_dir():
            raise FileNotFoundError(f"PyInstaller did not create {app_bundle}")
        _forbid_gpl(app_bundle)
        _finish_app(app_bundle)                  # the license texts are inside it (--add-data above)
        _disk_image(app_bundle, archive)
        return archive

    folder = DIST / APP_NAME
    executable = folder / (f"{APP_NAME}.exe" if is_windows else APP_NAME)
    if not executable.is_file():
        raise FileNotFoundError(f"PyInstaller did not create {executable}")
    _check_content(executable, folder)
    _copy_notices(folder)
    if not is_windows:
        _system_libraries(folder)
    _forbid_gpl(folder)
    if is_windows:
        shutil.copyfile(WINDOWS_ICON, DIST / "setup.ico")
        return folder
    with tarfile.open(archive, "w:gz") as tar:
        tar.add(folder, arcname=folder.name)
    return archive


def main() -> int:
    args = parse_args()
    shutil.rmtree(BUILD, ignore_errors=True)
    shutil.rmtree(DIST, ignore_errors=True)
    try:
        output = build(args.asset)
        print(f"Created {output.relative_to(ROOT)}")
        return 0
    finally:
        shutil.rmtree(BUILD, ignore_errors=True)  # Intermediate files only.


if __name__ == "__main__":
    raise SystemExit(main())
