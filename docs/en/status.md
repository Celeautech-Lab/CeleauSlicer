[Documentation](index.md) › Good to know

# What was really tested

The honest list: printed, simulated, or only calculated.

## Tested on a printer

Printed on a real machine.

Nothing yet.

## Tested on the computer

Nothing to print here: checked by automatic tests.

- [The window](window.md)
- [Models and plates](models.md)
- [Where a setting applies](settings-levels.md)
- [Profiles](profiles.md)
- [Planning and costs](planning.md)
- [The .celeau file](celeau-file.md)
- [The Settings page](options.md)
- [Command line and sources](command-line.md)
- [Mesh simplification](simplify.md)
- [Settings from another slicer](foreign_settings.md)
- [Measure](measure.md)
- [Only the changed settings](only_changed.md)
- [Slicing in the background](background.md)

## Tested on Windows

Tried by hand on Windows 11. The Linux and macOS versions were only checked by automatic tests, never on a real computer.

- [Install, update, remove](install.md)
- [Use plugins](use-plugins.md)
- [Write a plugin](plugins.md)

## Partly tested

Tried with Claude for desktop on Windows, from the request to the G-code. The start of a print: only on simulated printers. ChatGPT and Gemini: not tried.

- [Print by talking to an AI](assistant.md)

## Never printed

The G-code is checked by calculation (automatic tests), not on a machine.

- [First print](first-print.md)
- [Simple mode](simple-mode.md)
- [Brush and volumes](brush.md)
- [Several filaments in one part](filaments.md)
- [Preview](preview.md)
- [Test benches](benches.md)
- [Describe your printer](printer.md)
- [Print in series](series.md)
- [Transition](transition.md)
- [G-code from other slicers](other-gcode.md)
- [Thinnest part for the belt](belt_peel.md)
- [Tight arrangement](nest.md)
- [Stacked copies](stack.md)
- [Wear of the bed](bed_wear.md)
- [Objects one after the other](one_by_one.md)
- [Save time and material](what_if.md)
- [Ejection by the print head](push_off.md)
- [Resume a failed print](resume_print.md)
- [Check before printing](print_check.md)
- [Settings of a material](material_own.md)
- [Layer height drawn by hand](drawn_layers.md)
- [Small contours slower](small_walls.md)
- [Bevelled seam](scarf.md)
- [Gradual slow-down on overhangs](overhang_steps.md)
- [Exact height](exact_height.md)
- [Curved top surfaces (non-planar)](curved_tops.md)
- [Sloped Z hop](zhop_ramp.md)
- [Extra length after a retraction](restart_extra.md)
- [Early stop at the end of the lines](coast.md)
- [Gradual changes of flow](even_flow.md)
- [Slower as the part gets taller](tall_slow.md)
- [Layers of two colors in turn](mix_filaments.md)
- [Brick layers](brick.md)
- [Settings by height](height_ranges.md)
- [Settings zone](settings_zone.md)
- [Denser infill near the surfaces](dense_skin.md)
- [Infill only under the ceilings](tree_infill.md)
- [Infill every few layers](thick_infill.md)
- [Brim at the corners only](brim_ears.md)
- [Draft shield](draft_shield.md)
- [No support under the bridges](bare_bridges.md)
- [Overhangs in arcs, without support](arc_overhangs.md)
- [Interlocking of two materials](interlock.md)
- [Raft](raft.md)
- [Try only this zone](try_zone.md)
- [Pause to put something inside](inserts.md)
- [Parts larger than the bed](fit_bed.md)
- [Cut with joints](cut_joints.md)
- [Text and personalised series](lettering.md)
- [Logo on a part](logo.md)
- [Photo to part](photo.md)
- [Set up my printer](tune_printer.md)
- [Round beds and other origins](bed_shape.md)
- [Other filament diameters and pellet heads](feed.md)
- [Replacements and scripts after the slicing](gcode_steps.md)
- [Arcs in the G-code (G2, G3)](arcs.md)
- [Binary G-code (.bgcode)](binary_gcode.md)
- [Settings: Quality](settings-quality.md)
- [Settings: Strength](settings-strength.md)
- [Settings: Support](settings-support.md)
- [Settings: Speed](settings-speed.md)
- [Settings: Special](settings-special.md)
- [Settings: Several filaments](settings-multi.md)
- [Settings: Filament](settings-filament.md)
- [Settings: Printer](settings-printer.md)
- [Settings: Ejection](settings-ejection.md)

## Not tested on a real printer

Only tried with simulated printers.

- [Connect a printer](connect.md)
- [Spools (Spoolman)](spoolman.md)
- [Print queue](print_queue.md)
- [Real print times](true_times.md)
- [Scales](scales.md)
- [Print log](print_log.md)
- [Drop one object during a print](skip_object.md)
- [When a print is over](after_print.md)
- [Klipper control](klipper_control.md)
- [Flatness of the bed](bed_mesh.md)

## Not tested with a real camera

Only tried with made-up pictures and a simulated printer.

- [Empty bed check](bed_check.md)

## Not tested with printed parts

The calculation is checked by automatic tests. No printed part was measured.

- [Weigh the parts](weigh_parts.md)
- [Shrinkage of the material](shrinkage.md)
- [Size of the holes](holes.md)

## Not tested with real bars

The statistics were compared with statsmodels and SciPy. No bar was printed nor broken.

- [Engineer mode](engineer.md)
- [Plans of experiments](experiments.md)
