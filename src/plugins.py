"""Plugins written by other people: read without running them, installed after an agreement, loaded behind celeau_plugin.py.

A plugin has the rights of the user on this computer: Python cannot hold it in a cage, and nothing here says otherwise. What is
done: its code is only run once the user said yes to that very file, what it seems to use is shown before, one that fails is
named and does not take the slicer with it, and the G-code that it returns is compared with the one it was given.
"""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
import types
import zipfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

import celeau_plugin as api

NEEDED = ("ID", "TITLE", "TIP", "VERSION", "AUTHOR", "LICENSE", "API")
HOOKS = ("before_layers", "gcode", "check", "facts", "start")
MOST = 60_000_000                                   # bytes
TRY, WITHOUT = "CELEAUSLICER_TRY_PLUGIN", "CELEAUSLICER_NO_PLUGINS"         # --plugin FILE, --no-plugins

# What reading the code can tell. (modules, functions called by their name, what is said)
_USES = (({"socket", "ssl", "urllib", "http", "ftplib", "smtplib", "poplib", "imaplib", "xmlrpc", "asyncio", "requests", "httpx", "aiohttp", "websocket",
           "websockets", "PySide6.QtNetwork", "PySide6.QtWebSockets"}, set(), "the network"),
         ({"subprocess", "ctypes", "cffi", "multiprocessing", "winreg", "signal", "pty"}, {"system", "popen", "startfile", "QProcess", "startDetached"}, "other programs"),
         ({"os", "shutil", "pathlib", "glob", "tempfile", "io", "sqlite3"}, {"open"}, "files of this computer"),
         ({"importlib", "marshal", "pickle", "codeop", "runpy"}, {"exec", "eval", "compile", "__import__"}, "code that it makes while running: it cannot be read in advance"),
         ({"ui", "slicer", "extras", "settings", "printers", "assistant", "plugins", "output", "jobs", "lab", "share"}, set(), "the inside of CeleauSlicer: an update can break it"))


class PluginError(ValueError):
    """Said to the user as it is."""


@dataclass
class Info:
    """What a file says of itself."""
    id: str
    title: str
    tip: str
    version: str
    author: str
    license: str
    api: int
    link: str = ""
    does: list[str] = field(default_factory=list)        # hooks that it has
    uses: list[str] = field(default_factory=list)
    settings: bool = False
    french: dict[str, str] = field(default_factory=dict)
    help: str = ""          # its page of the documentation, in Markdown
    help_fr: str = ""


@dataclass
class External:
    info: Info
    on: bool = True
    error: str = ""             # why it does not run
    loaded: bool = False
    trial: bool = False         # started with --plugin, not installed


ALL: dict[str, External] = {}
SKIPPED = ""                    # why none was loaded: "asked" or "failed"


# ---------------------------------------------------------------- reading
def _files(path: Path) -> dict[str, bytes]:
    """{name: content} of a plugin: one .py file, or an archive with plugin.py and what goes with it."""
    path = Path(path)
    try:
        if path.is_dir():
            found = {p.relative_to(path).as_posix(): p.read_bytes() for p in sorted(path.rglob("*")) if p.is_file() and "__pycache__" not in p.parts}
        elif path.suffix.lower() == ".zip":
            with zipfile.ZipFile(path) as z:
                rows = [i for i in z.infolist() if not i.is_dir() and "__pycache__" not in i.filename and not i.filename.startswith("__MACOSX")]
                if len(rows) > 2000 or sum(i.file_size for i in rows) > MOST:
                    raise PluginError("This archive is too large for a plugin")
                found = {i.filename.replace("\\", "/"): z.read(i) for i in rows}
            tops = {n.split("/")[0] for n in found}
            if "plugin.py" not in found and len(tops) == 1:             # a folder in the archive
                found = {n.split("/", 1)[1]: b for n, b in found.items() if "/" in n}
        elif path.suffix.lower() == ".py":
            found = {"plugin.py": path.read_bytes()}
        else:
            raise PluginError("A plugin is a .py file, or a .zip with plugin.py")
    except (OSError, zipfile.BadZipFile, RuntimeError, NotImplementedError) as exc:
        raise PluginError(f"This file cannot be read: {exc}") from None
    if "plugin.py" not in found:
        raise PluginError("There is no plugin.py in this archive")
    for name in found:
        pure = PurePosixPath(name)
        if pure.is_absolute() or ".." in pure.parts or ":" in name:
            raise PluginError("This archive wants to write outside its folder")
    return found


def _digest(files: dict[str, bytes]) -> str:
    h = hashlib.sha256()
    for name in sorted(files):
        h.update(f"{name}\0{len(files[name])}\0".encode())
        h.update(files[name])
    return h.hexdigest()


def _parse(raw: bytes, name: str) -> ast.Module:
    try:
        return ast.parse(raw)
    except (SyntaxError, ValueError) as exc:
        raise PluginError(f"{name} is not a Python file that can be read: {exc}") from None


def _uses(files: dict[str, bytes]) -> list[str]:
    modules, calls = set(), set()
    for name, raw in files.items():
        if name.endswith(".py"):
            for node in ast.walk(_parse(raw, name)):
                if isinstance(node, ast.Import):
                    modules |= {a.name for a in node.names}
                elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                    modules |= {node.module, *(f"{node.module}.{a.name}" for a in node.names)}
                    calls |= {a.name for a in node.names}
                elif isinstance(node, ast.Call):
                    calls.add(getattr(node.func, "id", getattr(node.func, "attr", "")))
    modules |= {m.split(".")[0] for m in modules}
    out = [said for mods, fns, said in _USES if modules & mods or calls & fns]
    if any(n.lower().endswith((".pyd", ".dll", ".so", ".dylib", ".exe", ".pyc")) for n in files):
        out.append("compiled files: what they do cannot be read")
    return out


def read(path: Path) -> Info:
    """What the plugin says of itself, without running a line of it."""
    return _info(_files(path))


def _info(files: dict[str, bytes]) -> Info:
    tree, said, functions = _parse(files["plugin.py"], "plugin.py"), {}, set()
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            functions.add(node.name)
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name == "SETTINGS":
                said[name] = True
            else:
                try:
                    said[name] = ast.literal_eval(node.value)
                except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
                    pass
    missing = [n for n in NEEDED if not said.get(n)]
    if missing:
        raise PluginError(f"This is not a plugin, or its author forgot something: {', '.join(missing)}")
    if not isinstance(said["API"], int) or said["API"] > api.API:
        raise PluginError(f"This plugin needs a newer version of CeleauSlicer (interface {said['API']}, this one has {api.API})")
    ident = str(said["ID"])
    if not re.fullmatch(r"[a-z][a-z0-9_]{2,39}", ident):
        raise PluginError("The ID of a plugin has 3 to 40 characters: small letters, digits and _")

    def words(name: str, most: int) -> str:
        return " ".join(str(said.get(name, "")).split())[:most]
    link = words("LINK", 300)
    return Info(ident, words("TITLE", 60), words("TIP", 600), words("VERSION", 30), words("AUTHOR", 80), words("LICENSE", 80), said["API"],
                link if link.startswith("https://") else "", [h for h in HOOKS if h in functions], _uses(files), bool(said.get("SETTINGS")),
                dict(line.split(" => ", 1) for line in _french(said.get("FRENCH")).splitlines()),
                str(said.get("HELP", ""))[:20_000], str(said.get("HELP_FR", ""))[:20_000])


# ----------------------------------------------------------- on this computer
def folder() -> Path:
    import settings
    return settings.user_config_dir() / "plugins"


def _kept() -> dict:
    try:
        data = json.loads((folder() / "installed.json").read_text(encoding="utf-8"))
        return {k: v for k, v in data.items() if isinstance(v, dict) and re.fullmatch(r"[a-z][a-z0-9_]{2,39}", k)} if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _keep(data: dict) -> None:
    folder().mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".installed-", dir=folder())
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=1)
    os.replace(tmp, folder() / "installed.json")


def install(path: Path) -> Info:
    """Copies the plugin. The user has agreed: it runs from the next start."""
    files = _files(path)
    info = _info(files)
    folder().mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix=".new-", dir=folder()))
    try:
        for name, raw in files.items():
            (tmp / name).parent.mkdir(parents=True, exist_ok=True)
            (tmp / name).write_bytes(raw)
        place = folder() / info.id
        shutil.rmtree(place, ignore_errors=True)
        os.replace(tmp, place)
    except OSError as exc:
        raise PluginError(f"Not installed: {exc}") from None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    _keep({**_kept(), info.id: {"on": True, "sha256": _digest(files)}})
    ALL[info.id] = External(info)
    return info


def switch(ident: str, on: bool) -> None:
    kept = _kept()
    if ident in kept:
        _keep({**kept, ident: {**kept[ident], "on": bool(on)}})
    if ident in ALL:
        ALL[ident].on = bool(on)


def without(ident: str) -> bool:
    """The user does without it: turned off, removed or never installed. False when it should run and does not."""
    return ident not in ALL or not ALL[ident].on


def remove(ident: str) -> None:
    """With what it kept on this computer."""
    import extras
    _keep({k: v for k, v in _kept().items() if k != ident})
    shutil.rmtree(folder() / ident, ignore_errors=True)
    (extras._folder() / f"user_{ident}.json").unlink(missing_ok=True)
    ALL.pop(ident, None)


# ---------------------------------------------------------------- starting
def begin() -> None:
    """Called by the window before anything: a mark that a start which never ends leaves behind."""
    try:
        mark = folder() / "starting"
        if mark.exists():
            os.environ[WITHOUT] = "failed"
        elif _kept():
            mark.write_text("", encoding="utf-8")
    except OSError:
        pass


def ready() -> None:
    try:
        (folder() / "starting").unlink(missing_ok=True)
    except OSError:
        pass


def load_all() -> None:
    """Adds to extras.ALL the plugins that are on. Never raises."""
    global SKIPPED
    import extras
    ALL.clear()
    SKIPPED = "failed" if os.environ.get(WITHOUT) == "failed" else "asked" if os.environ.get(WITHOUT) else ""
    rows = [(ident, folder() / ident, kept) for ident, kept in _kept().items()]
    if trial := os.environ.get(TRY):
        rows.append(("", Path(trial), {"on": True}))
    for ident, place, kept in rows:
        try:
            files = _files(place)
            info = _info(files)
        except PluginError as exc:
            ALL[ident or "trial"] = External(Info(ident or "trial", ident or place.name, "", "", "", "", 1), kept.get("on") is True, str(exc), trial=not ident)
            continue
        ext = ALL[info.id] = External(info, kept.get("on") is True, trial=not ident)
        if ident and _digest(files) != kept.get("sha256"):
            ext.error = "Its files changed since you installed it: install it again if you changed them yourself"
        elif info.id in extras.ALL:
            ext.error = "A plugin of the application already has this ID"
        elif ext.on and not SKIPPED:
            try:
                extras.ALL[f"user_{info.id}"] = _adapter(ext, _run(info.id, place), files)
                ext.loaded = True
            except (Exception, SystemExit) as exc:  # noqa: BLE001 - whatever it does, the slicer starts
                ext.error = _why(exc)


def _run(ident: str, place: Path) -> types.ModuleType:
    """Runs plugin.py as a package, so that ``from .other import x`` finds the files beside it."""
    source, name = (place if place.is_file() else place / "plugin.py"), f"celeau_user_{ident}"
    if source.suffix == ".zip":
        raise PluginError("Unzip it first: --plugin takes a .py file or a folder")
    spec = importlib.util.spec_from_file_location(name, source, submodule_search_locations=[str(source.parent)])
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    before, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    finally:
        sys.dont_write_bytecode = before
    return module


def _why(exc: BaseException) -> str:
    """The error, and the line of the plugin where it happened."""
    at, tb = "", exc.__traceback__
    while tb is not None:
        if tb.tb_frame.f_globals.get("__name__", "").startswith("celeau_user_"):
            at = f" (line {tb.tb_lineno})"
        tb = tb.tb_next
    return f"{type(exc).__name__}: {exc}{at}" if not isinstance(exc, PluginError) else str(exc)


# --------------------------------------------------- what the slicer sees of it
def _key(ident: str, key: str) -> str:
    return f"user_{ident}_{key}"


def _rows(ident: str, declared) -> list[tuple]:
    out, seen = [], set()
    for s in declared:
        if not isinstance(s, api.Setting) or not re.fullmatch(r"[a-z][a-z0-9_]{0,39}", s.key) or s.key in seen:
            raise PluginError("SETTINGS: each one is made with number, whole, yes_no, text or choice, with its own key")
        seen.add(s.key)
        more = {"tip": s.tip, "per_object": s.per_object}
        if s.choices:
            if s.default not in [c[0] for c in s.choices]:
                raise PluginError(f"SETTINGS: the default of {s.key} is not one of its choices")
            more["choices"] = s.choices
        elif isinstance(s.default, (int, float)) and not isinstance(s.default, bool):
            if not s.low <= s.default <= s.high:
                raise PluginError(f"SETTINGS: the default of {s.key} is out of its limits")
            more.update(unit=s.unit, lo=s.low, hi=s.high)
        out.append((_key(ident, s.key), s.label, s.default, more))
    return out


def _views(ident: str, config: dict) -> tuple:
    """Settings of the plugin, and those of the slicer."""
    start = _key(ident, "")
    return (types.MappingProxyType({k[len(start):]: v for k, v in config.items() if k.startswith(start)}),
            types.MappingProxyType({k: v for k, v in config.items() if not k.startswith("user_")}))


def _plate(ident: str, project, plate) -> tuple[api.Plate, api.Job]:
    parts = []
    for i in plate.items:
        if i.kind == "part":
            part = api.Part(i.name, tuple(round(float(v), 3) for v in project.size(i)), tuple(map(tuple, i.copies)), *_views(ident, project.item_config(plate, i)),
                            lambda i=i: project.geometry(i).copy())
            object.__setattr__(part, "_id", i.id)
            parts.append(part)
    return api.Plate(plate.name, tuple(parts)), api.Job(*_views(ident, project.plate_config(plate)))


def _texts(ext: External, got) -> list[str]:
    return [f"{ext.info.title}: {t}" for t in got or [] if isinstance(t, str) and t.strip()][:20]


def _french(said) -> str:
    return "\n".join(line for line in str(said or "").strip("\n").splitlines() if all(p.strip() for p in line.split(" => ", 1)) and " => " in line)


def _adapter(ext: External, m: types.ModuleType, files: dict[str, bytes]) -> types.SimpleNamespace:
    """A feature of src/extras, made from the functions of the plugin."""
    from slicer.limits import Reach
    info, ident = ext.info, ext.info.id
    has = {h for h in HOOKS if callable(getattr(m, h, None))}
    out = types.SimpleNamespace(TITLE=info.title, TIP=info.tip, ASKED=info.author, ORDER=100, GROUP="user", PLUGIN=True, EXTERNAL=ext,
                                FRENCH=_french(getattr(m, "FRENCH", "")), __name__=f"extras.user_{ident}")
    rows = _rows(ident, getattr(m, "SETTINGS", ()))
    if rows:
        out.SETTINGS = (("process", "Special", info.title, rows),)

    def fail(exc) -> Exception:
        from slicer.engine import EngineError
        return EngineError(f"The plugin “{info.title}” failed: {_why(exc)}. Turn it off to slice without it")

    if has & {"before_layers", "gcode"}:             # it changes the file: written in the file, and in what tells whether a plate must be sliced again
        mark = f"{ident} {info.version} ({_digest(files)[:8]})"
        out.MARK = mark

        def rewrite(config: dict, text: str) -> str:
            if "gcode" in has:
                try:
                    new = m.gcode(text, api.Job(*_views(ident, config)))
                    if not isinstance(new, str):
                        raise PluginError("it did not give any G-code back")
                    Reach.of(text).widen(config).check(new)
                    text = new
                except (Exception, SystemExit) as exc:  # noqa: BLE001
                    raise fail(exc) from None
            head, _, rest = text.partition("\n")
            return f"{head}\n; plugin = {mark}\n{rest}"
        out.rewrite = rewrite
    if "before_layers" in has:
        def at_heights(config: dict) -> list[tuple[float, str]]:
            try:
                got = [(float(z), str(text)) for z, text in m.before_layers(api.Job(*_views(ident, config))) or []]
                for _z, text in got:
                    Reach().widen(config).check(text)
                return got
            except (Exception, SystemExit) as exc:  # noqa: BLE001
                raise fail(exc) from None
        out.at_heights = at_heights
    if "check" in has:
        out.problems = lambda project, plate: _texts(ext, m.check(*_plate(ident, project, plate)))
    if "facts" in has:
        def facts(project, plate, result) -> list[str]:
            made = api.Result(result.time_s, result.filament_mm, len(result.layers), result.height) if result else None
            return _texts(ext, m.facts(*_plate(ident, project, plate), made)) if made else []
        out.facts = facts
    if "start" in has:
        def window(win) -> None:
            from ui.plugin_app import PluginApp
            try:
                m.start(PluginApp(win, ext))
            except (Exception, SystemExit) as exc:  # noqa: BLE001
                ext.error = _why(exc)
        out.window = window
    return out
