"""Command line: check, generate or describe a series without the interface.

    celeauslicer check FOLDER [--preset NAME | --transition-file FILE]
    celeauslicer generate FOLDER -o OUT [--cycles N] [--start-part N]
                 [--no-markers] [--m117] [--no-trace]
                 [--split-max-g G] [--split-max-h H]
                 [--preset NAME | --transition-file FILE] [--force] [--overwrite]
    celeauslicer sheet FOLDER -o SHEET.csv|SHEET.html [--cycles N] [...]
    celeauslicer slice MODEL... -o OUT.gcode|OUT.celeau [--printer NAME]
                 [--filament NAME] [--process NAME] [--set KEY=VALUE]... [--copies N]
                 [--extra-filament NAME[:#RRGGBB]]... [--assemble]
    celeauslicer build FILE.celeau -o OUT.gcode [--cycles N] [...]

The order and occurrences come from ``serie.csv`` in FOLDER (required by
``generate`` and ``sheet``). The transition, its measured duration, the
startup time, the machine limits and the costs come from the settings of the
interface (read only) unless given on the command line.

Exit codes: 0 success, 1 error, 2 warnings (``generate`` without ``--force``),
3 nothing written because an output exists (no ``--overwrite``).
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

try:
    from . import app_info, export, gcode_meta, output, planning, sequencer, series, settings
    from .plan import ExecutionPlan, PlanItem
except ImportError:
    import app_info
    import export
    import gcode_meta
    import output
    import planning
    import sequencer
    import series
    import settings
    from plan import ExecutionPlan, PlanItem

EXIT_OK, EXIT_ERROR, EXIT_WARNINGS, EXIT_EXISTS = 0, 1, 2, 3


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="celeauslicer",
        description=f"{app_info.NAME} {app_info.VERSION} — command line.")
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p: argparse.ArgumentParser) -> None:
        p.add_argument("folder", type=Path)
        group = p.add_mutually_exclusive_group()
        group.add_argument("--preset", help="transition preset name (default: selected preset)")
        group.add_argument("--transition-file", type=Path,
                           help="read the transition G-code from this file")
        p.add_argument("--transition-s", type=float,
                       help="measured duration of one transition in seconds "
                            "(default: the preset's)")
        p.add_argument("--cycles", type=int, help="override the cycles of serie.csv")

    check = sub.add_parser("check", help="validate a folder; print estimates and warnings")
    common(check)

    gen = sub.add_parser("generate", help="compose the series described by serie.csv")
    common(gen)
    gen.add_argument("-o", "--output", type=Path, required=True)
    gen.add_argument("--start-part", type=int, default=1, help="resume at part N (1-based)")
    gen.add_argument("--parts", default="", metavar="LIST", help="only these parts, e.g. 37- or 3,12,40-45")
    gen.add_argument("--pause-every", type=int, default=0, metavar="N", help="PAUSE after every N parts")
    gen.add_argument("--no-markers", action="store_true", help="no '; PART i/N' comments")
    gen.add_argument("--m117", action="store_true", help="add 'M117 Part i/N' before each part")
    gen.add_argument("--no-trace", action="store_true", help="no traceability comment block")
    gen.add_argument("--split-max-g", type=float, help="max filament per output file (g)")
    gen.add_argument("--split-max-h", type=float, help="max duration per output file (h)")
    gen.add_argument("--force", action="store_true", help="generate despite warnings")
    gen.add_argument("--overwrite", action="store_true", help="replace existing output files")

    sheet = sub.add_parser("sheet", help="write a production sheet (.csv or .html)")
    common(sheet)
    sheet.add_argument("-o", "--output", type=Path, required=True)
    sheet.add_argument("--overwrite", action="store_true")
    sl = sub.add_parser("slice", help="slice models on one plate, or make a .celeau series")
    sl.add_argument("models", type=Path, nargs="+", help="STL, 3MF, OBJ or STEP files")
    sl.add_argument("-o", "--output", type=Path, required=True, help="OUT.gcode, or OUT.celeau")
    for scope in ("printer", "filament", "process"):
        sl.add_argument(f"--{scope}", help=f"{scope} profile name")
    sl.add_argument("--firmware", choices=("klipper", "marlin"), help="printer without a profile, with --set for its sizes")
    sl.add_argument("--drive", choices=("direct", "bowden"), default="direct", help="extruder of a printer without a profile")
    sl.add_argument("--set", action="append", default=[], metavar="KEY=VALUE", help="change one setting")
    sl.add_argument("--copies", type=int, default=1)
    sl.add_argument("--extra-filament", action="append", default=[], metavar="NAME[:#RRGGBB]",
                    help="filament 2, 3… of a multi-material part (experimental)")
    sl.add_argument("--assemble", action="store_true",
                    help="one part from all the models, at the places of the files; body N gets filament N")
    sl.add_argument("--auto-orient", action="store_true")
    sl.add_argument("--force", action="store_true", help="slice despite placement problems")
    sl.add_argument("--overwrite", action="store_true")

    bd = sub.add_parser("build", help="slice a .celeau series if needed and compose it")
    bd.add_argument("series", type=Path)
    bd.add_argument("-o", "--output", type=Path, required=True)
    bd.add_argument("--cycles", type=int)
    bd.add_argument("--parts", default="", metavar="LIST", help="only these parts, e.g. 37- or 3,12,40-45")
    bd.add_argument("--force", action="store_true", help="generate despite warnings")
    bd.add_argument("--overwrite", action="store_true")
    return parser


def _slice(args) -> int:
    import copy

    from slicer import engine, job, mesh_io, multi, profiles
    from slicer.project import COLORS, SUFFIX, Item, Project
    from slicer.schema import MAX_FILAMENTS
    if args.output.exists() and not args.overwrite:
        print(f"error: {args.output.name} already exists (use --overwrite)", file=sys.stderr)
        return EXIT_EXISTS
    try:
        p = Project()
        for scope in ("printer", "filament", "process"):
            known = profiles.names(scope)
            name = getattr(args, scope) or (known[0] if known and (scope != "printer" or len(known) == 1) else "")
            if scope == "printer" and not name:
                given = {t.partition("=")[0].strip() for t in args.set}
                missing = [k for k in ("bed_x", "bed_y", "bed_z", "nozzle_diameter") if k not in given]
                if not args.firmware or missing:
                    raise ValueError("no printer chosen: use --printer NAME, or --firmware with --set for bed_x, bed_y, bed_z and nozzle_diameter")
                p.presets[scope], p.config[scope] = "Command line", {**profiles.get(scope, ""), **profiles.printer(args.firmware, args.drive)}
                continue
            if name not in known:
                raise ValueError(f"unknown {scope} profile {name!r} (available: {', '.join(known) or 'none'})")
            p.presets[scope], p.config[scope] = name, profiles.get(scope, name)
        from slicer.schema import BY_KEY, coerce
        for text in args.set:
            key, sep, value = text.partition("=")
            if not sep:
                raise ValueError(f"--set expects KEY=VALUE, not {text!r}")
            value = coerce(key.strip(), value.strip())
            p.config[BY_KEY[key.strip()].scope][key.strip()] = value
        for text in args.extra_filament:
            name, _, color = text.partition(":")
            if name not in profiles.names("filament"):
                raise ValueError(f"unknown filament profile {name!r} (available: {', '.join(profiles.names('filament'))})")
            if color and not multi.valid_color(color):
                raise ValueError(f"{color!r} is not a color: write it as #RRGGBB")
            if len(p.filaments) >= MAX_FILAMENTS:
                raise ValueError(f"no more than {MAX_FILAMENTS} filaments")
            p.extra.append({"preset": name, "config": profiles.get("filament", name), "color": color or COLORS[len(p.filaments) % len(COLORS)]})
        plate = p.plates[0]
        plate.name = args.models[0].stem
        models = [m for path in args.models for m in mesh_io.read(path)]
        top = len(p.filaments) - 1
        if args.assemble and len(models) > 1:
            models = [mesh_io.assemble(models, plate.name)]
        for m in models:
            item = Item(m.name, p.add_mesh(m.triangles), copies=copy.deepcopy([[0.0, 0.0]] * max(1, args.copies)))
            if top and len(m.bodies) > 1:
                item.bodies = [[name, count, min(k, top)] for k, (name, count) in enumerate(m.bodies)]
            if args.auto_orient:
                p.auto_orient(item, p.config["process"]["support_threshold"])
            plate.items.append(item)
        if not p.arrange(plate):
            print("warning: some objects do not fit on the bed", file=sys.stderr)
        problems = p.problems(plate)
        for text in problems:
            print(f"warning: {text}", file=sys.stderr)
        if problems and not args.force:
            print("Nothing sliced (use --force).", file=sys.stderr)
            return EXIT_WARNINGS
        r = job.slice_plate(p, plate)
        for name in r.damaged:
            print(f"warning: {name}: damaged mesh, repaired while slicing", file=sys.stderr)
        if args.output.suffix.lower() == SUFFIX:
            presets, active = settings.load_presets()
            p.transition = {"name": active, "gcode": dict(presets)[active], "duration_s": settings.load_durations().get(active)}
            p.save(args.output)
        else:
            args.output.write_text(plate.gcode, encoding="utf-8", newline="\n")
            output.finish([args.output])
    except (ValueError, OSError, mesh_io.ModelError, engine.EngineError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_ERROR
    grams = job.total_grams(p, plate, p.plate_config(plate), r)
    print(f"{args.output.name}: {job.duration(r.time_s)}, {grams:.1f} g, {len(r.layers)} layers")
    return EXIT_OK


def _build(args) -> int:
    from slicer import engine, job, schema
    from slicer.project import Project, ProjectError
    if args.output.exists() and not args.overwrite:
        print(f"error: {args.output.name} already exists (use --overwrite)", file=sys.stderr)
        return EXIT_EXISTS
    import tempfile
    try:
        p = Project.load(args.series)
        used = [q for q in p.plates if q.count > 0 and (q.items or q.external)]
        warned = False
        with tempfile.TemporaryDirectory(prefix="celeauslicer-") as tmp:
            items = []
            for n, plate in enumerate(used, 1):
                for text in p.problems(plate):
                    warned = True
                    print(f"warning: {plate.name}: {text}", file=sys.stderr)
                if not p.is_current(plate):
                    job.slice_plate(p, plate)
                path = Path(tmp) / f"{n:03d}_{''.join(c if c.isalnum() or c in ' -_' else '_' for c in plate.name)}.gcode"
                path.write_text(plate.gcode, encoding="utf-8", newline="\n")
                items.append(PlanItem(path, plate.count))
            transition = p.transition["gcode"]
            if transition is None:
                raise ValueError("this series has no transition")
            plan = ExecutionPlan("normal", args.cycles or p.cycles, items)
            if sequencer.count_parts(plan) > 1 and gcode_meta.PLACEHOLDER.search(transition):
                raise ValueError("the transition still has <SET_…> values to fill in")
            c = p.config["printer"]
            limits = job.limits(c)
            for w in gcode_meta.check_all([gcode_meta.analyze(i.path) for i in items], transition, limits):
                warned = True
                print(f"warning: {w.title}", file=sys.stderr)
            if warned and not args.force:
                print("Nothing generated (use --force).", file=sys.stderr)
                return EXIT_WARNINGS
            numbers = sequencer.parse_parts(args.parts, sequencer.count_parts(plan)) if args.parts else None
            count = sequencer.write_gcode(args.output, plan, transition, sequencer.ComposeOptions(
                part_markers=True, parts=numbers, pause_every=p.pause_every, pause_gcode=schema.pause(c)))
            output.finish([args.output])
    except (ValueError, OSError, ProjectError, engine.EngineError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_ERROR
    print(f"{args.output.name}: {count} parts")
    return EXIT_OK


def _transition(args) -> tuple[str, str, float | None]:
    if args.transition_file:
        name = args.transition_file.name
        gcode = args.transition_file.read_text(encoding="utf-8")
        duration = None
    else:
        presets, active = settings.load_presets()
        name = args.preset or active
        gcode = dict(presets).get(name)
        if gcode is None:
            raise SystemExit(f"error: unknown preset {name!r} "
                             f"(available: {', '.join(n for n, _ in presets)})")
        duration = settings.load_durations().get(name)
    if args.transition_s is not None:
        duration = args.transition_s if args.transition_s > 0 else None
    return name, gcode, duration


def _print_loaded(loaded: series.LoadedFolder) -> None:
    print(f"Folder: {loaded.folder.name}")
    total = len(loaded.valid_files) + len(loaded.invalid_files)
    print(f"Files: {len(loaded.valid_files)}/{total} valid")
    for issue in loaded.issues:
        print(f"  excluded  {issue.path.name}: {issue.reason}")
    for kind, items in loaded.csv_errors:
        for item in items:
            print(f"  serie.csv {kind}: {item}")


def _print_schedule(sched: planning.Schedule, rows, cycles: int, options: dict) -> None:
    t = gcode_meta.totals(rows, cycles)
    print(f"Parts: {t.parts} ({cycles} cycle{'s' if cycles > 1 else ''})")
    detail = [f"transitions {gcode_meta.format_seconds(sched.transition_s)} each"
              if sched.transition_s else "transition duration not set"]
    if sched.startup_s:
        detail.append(f"startup {gcode_meta.format_seconds(sched.startup_s)} per file")
    print(f"Estimated time: {gcode_meta.format_duration(sched.total_s)} ({', '.join(detail)})"
          + (f" — no estimate in: {', '.join(t.missing_time)}" if t.missing_time else ""))
    print(f"Filament: {gcode_meta.format_mass(sched.total_g)}"
          + (f" — no weight in: {', '.join(t.missing_filament)}" if t.missing_filament else ""))
    cost = gcode_meta.format_cost(sched.total_g, options["filament_price_per_kg"])
    if cost:
        print(f"Material cost: {cost}")
    if len(sched.files) > 1:
        print(f"Output files: {len(sched.files)}")
        for f in sched.files:
            print(f"  file {f.index}: parts {f.first}-{f.last}, "
                  f"{gcode_meta.format_duration(f.time_s)}, {gcode_meta.format_mass(f.grams)}")
    for error in sched.errors:
        print(f"  ! {error}")


def _print_warnings(warnings) -> None:
    if not warnings:
        print("Checks: OK")
        return
    print(f"Checks: {len(warnings)} warning(s)")
    for w in warnings:
        print(f"  ! {w.title}: {w.detail}")


def run(argv: list[str]) -> int:
    args = _parser().parse_args(argv)
    if args.command == "slice":
        return _slice(args)
    if args.command == "build":
        return _build(args)
    folder = args.folder.expanduser()
    if not folder.is_dir():
        print(f"error: not a folder: {folder}", file=sys.stderr)
        return EXIT_ERROR
    loaded = series.load_folder(folder)
    if loaded is None:
        print(f"error: no .gcode, .gco or .g file in {folder}", file=sys.stderr)
        return EXIT_ERROR
    try:
        preset, transition, transition_s = _transition(args)
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_ERROR
    options = settings.load_options()

    _print_loaded(loaded)
    print(f"Transition: {preset}")
    if loaded.csv_config is None and args.command in ("generate", "sheet"):
        print(f"error: {args.command} needs a valid serie.csv in the folder "
              "(order, occurrences and cycles)", file=sys.stderr)
        return EXIT_ERROR
    cycles = args.cycles if args.cycles is not None else (
        loaded.csv_config.cycles if loaded.csv_config else 1)
    if cycles < 1:
        print("error: --cycles must be >= 1", file=sys.stderr)
        return EXIT_ERROR

    rows = [(loaded.metas[p], c) for p, c in loaded.rows()]
    used = [m for m, c in rows if c > 0]
    warnings = gcode_meta.check_all(used, transition, options["limits"]) if used else []
    items = [PlanItem(m.path, c) for m, c in rows if c > 0]
    plan = ExecutionPlan(mode="normal", repetitions=cycles, items=items)
    by_path = {m.path: m for m, _ in rows}
    parts = [(by_path[p], cyc) for p, cyc in sequencer.expand(plan)] if items else []

    max_g = max_s = None
    if args.command == "generate":
        max_g = args.split_max_g
        max_s = args.split_max_h * 3600 if args.split_max_h else None
    start_part = getattr(args, "start_part", 1)
    numbers = None
    try:
        if getattr(args, "parts", ""):
            numbers = sequencer.parse_parts(args.parts, len(parts))
        if parts:
            sched = planning.build(parts, transition_s, options["startup_s"], start_part,
                                   max_g, max_s, numbers)
        else:
            sched = planning.Schedule([], [], None, None, transition_s, options["startup_s"])
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_ERROR
    _print_schedule(sched, rows, cycles, options)
    _print_warnings(warnings)

    if args.command == "check":
        return EXIT_WARNINGS if warnings else EXIT_OK
    if not items:
        print("error: all occurrences are 0", file=sys.stderr)
        return EXIT_ERROR

    output = args.output.expanduser()
    if not output.parent.is_dir():
        print(f"error: folder does not exist: {output.parent}", file=sys.stderr)
        return EXIT_ERROR

    if args.command == "sheet":
        if output.exists() and not args.overwrite:
            print(f"Not written: {output} exists (use --overwrite).", file=sys.stderr)
            return EXIT_EXISTS
        suffix = output.suffix.lower()
        if suffix not in (".csv", ".html", ".htm"):
            print("error: the sheet must end with .csv or .html", file=sys.stderr)
            return EXIT_ERROR
        sheet = export.build_sheet(
            rows, cycles, sched, loaded.folder.name, preset,
            datetime.now().astimezone().isoformat(timespec="minutes"),
            options["filament_price_per_kg"], options["machine_rate_per_h"],
            [f"{w.title}: {w.detail}" for w in warnings], options)
        if suffix == ".csv":
            export.write_csv(sheet, output)
        else:
            output.write_text(export.to_html(sheet), encoding="utf-8")
        print(f"Written: {output}")
        return EXIT_OK

    if warnings and not args.force:
        print("Not generated: review the warnings, then use --force.", file=sys.stderr)
        return EXIT_WARNINGS
    targets = planning.split_names(output, len(sched.files))
    existing = [t for t in targets if t.exists()]
    if existing and not args.overwrite:
        print(f"Not generated: {', '.join(t.name for t in existing)} already exist(s) "
              "(use --overwrite).", file=sys.stderr)
        return EXIT_EXISTS

    base = sequencer.ComposeOptions(part_markers=not args.no_markers, progress_m117=args.m117,
                                    parts=numbers, pause_every=max(0, args.pause_every))
    stamp = datetime.now().astimezone().isoformat(timespec="seconds")

    def comments(index: int, count: int, opts: sequencer.ComposeOptions) -> list[str]:
        if args.no_trace:
            return []
        return sequencer.traceability_lines(plan, transition, preset, opts, app_info.VERSION,
                                            index, count, stamp)

    lasting = planning.part_times(sched)
    if lasting:
        base.part_times = [lasting.get(n, 0.0) for n in range(1, sequencer.count_parts(plan) + 1)]
    try:
        written = sequencer.write_series(targets, [(f.first, f.last) for f in sched.files],
                                         plan, transition, base, comments)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_ERROR
    for path, f in zip(written, sched.files):
        print(f"Written: {path} (parts {f.first}-{f.last})")
    return EXIT_OK


def attach_windows_console() -> None:
    """Windowed Windows builds have no console: reuse the parent one, if any."""
    if sys.platform != "win32" or sys.stdout is not None:
        return
    try:
        import ctypes

        if ctypes.windll.kernel32.AttachConsole(-1):  # ATTACH_PARENT_PROCESS
            sys.stdout = open("CONOUT$", "w", encoding="utf-8", buffering=1)  # noqa: SIM115
            sys.stderr = open("CONOUT$", "w", encoding="utf-8", buffering=1)  # noqa: SIM115
    except (AttributeError, OSError):
        pass
