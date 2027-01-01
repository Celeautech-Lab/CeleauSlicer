# Documentation

Everything about CeleauSlicer: guides, one page for each function, and every setting.

> **Not tested on a printer yet.** Each page says what was really tried. The list: [What was really tested](status.md)

## Get started

| Page | What it is |
| --- | --- |
| [What it can do](features.md) | The whole list. What is experimental, or in a plugin, has its own page. |
| [Install, update, remove](install.md) | Windows, macOS and Linux. No account, no administrator rights. |
| [First print](first-print.md) | From an empty window to a part on the bed, in six steps. |
| [The window](window.md) | Its pages, the mouse, the keyboard, and how to get help from anywhere. |
| [Simple mode](simple-mode.md) | Say what each part is for: the software sets the rest, and says why. |

## Prepare a plate

| Page | What it is |
| --- | --- |
| [Models and plates](models.md) | Add, place, turn, size, copy and cut the parts. |
| [Brush and volumes](brush.md) | Say by hand where the supports, the seam, the colors or another infill go. |
| [Where a setting applies](settings-levels.md) | The same setting can be given to the whole series, to one plate, or to one object. |
| [Profiles](profiles.md) | Printers, filaments, print and object settings, kept under a name and shared in one file. |
| [Several filaments in one part](filaments.md) | For AMS-like changers, tool changers, or changes by hand. |
| [Preview](preview.md) | What the printer will really do, layer by layer. |
| [Test benches](benches.md) | A piece, or a grid of tiles, that shows a setting at several values, each one written in relief. |

## Printers

| Page | What it is |
| --- | --- |
| [Describe your printer](printer.md) | No machine is preset. Yours is read in a file made for it, or typed. |
| [Connect a printer](connect.md) | Send, start and follow a print from the application, on the local network. |

## Several prints in a row

| Page | What it is |
| --- | --- |
| [Print in series](series.md) | A list of plates printed one after the other from a single G-code, with something that takes the parts off in between. |
| [Transition](transition.md) | The G-code between two parts: lift, wait for the bed to cool, take the part off, get ready for the next one. |
| [Planning and costs](planning.md) | When each part will be finished, how to split a long series, and what it costs. |
| [The .celeau file](celeau-file.md) | One file holds the whole series, and reopens it exactly as it was left. |
| [G-code from other slicers](other-gcode.md) | Chain files made elsewhere: PrusaSlicer, OrcaSlicer, Bambu Studio, Cura. |

## Engineer mode

| Page | What it is |
| --- | --- |
| [Engineer mode](engineer.md) *(a plugin)* | The Lab page: test bars for a material and its measured strength, plans of experiments, the history of what was printed and the tests made on real parts. |
| [Plans of experiments](experiments.md) | Change several settings at once, and learn more from fewer prints. |

## Plugins and AI

| Page | What it is |
| --- | --- |
| [Use plugins](use-plugins.md) | What only serves some printers, some trades or some tastes is off until you turn it on. |
| [Write a plugin](plugins.md) | A Python file that adds settings, G-code, warnings, buttons or pages. |
| [Print by talking to an AI](assistant.md) | Say what you need, the AI prepares the plate, and starts the print when you say yes. Off by default. |

## Good to know

| Page | What it is |
| --- | --- |
| [Safety](safety.md) | What this software checks, what it cannot know, and how to try something new without breaking a machine. |
| [Problems and messages](problems.md) | What a message means, and what to try. |
| [What was really tested](status.md) | The honest list: printed, simulated, or only calculated. |
| [The Settings page](options.md) | Appearance, costs, series, level of detail, AI, files. |
| [Command line and sources](command-line.md) | Slice without the window, and run the application from its source code. |

## Production in series

| Page | What it is |
| --- | --- |
| [Empty bed check](bed_check.md) *(a plugin)* | After each ejection, compares the picture of the camera with an empty bed. |
| [Thinnest part for the belt](belt_peel.md) *(a plugin)* | On a belt, a part that is too thin and too flexible goes round the roller instead of coming off. |
| [Spools (Spoolman)](spoolman.md) *(a plugin)* | Links each filament to a spool of your Spoolman server: warns when the spool is too short for the series, and takes off what each print used. |
| [Tight arrangement](nest.md) *(a plugin)* | Puts the parts into the hollows of each other and turns them, from their real outline instead of a rectangle: more parts on each plate. |
| [Print queue](print_queue.md) *(a plugin)* | Files that start one after the other, on one or several printers, now or from a given time. |
| [Stacked copies](stack.md) *(a plugin)* | Prints flat parts on top of each other, with one empty layer between them, to be pulled apart afterwards: a whole batch without ejection. |
| [Real print times](true_times.md) | Compares each finished print with its estimate, then corrects the durations of this printer: preview, planning, expected end. |
| [Weigh the parts](weigh_parts.md) *(a plugin)* | Compares the mass of printed parts with the predicted one: corrects the flow ratio, and shows a drift or a bad part in a series. |
| [Scales](scales.md) *(a plugin)* | As many scales as you want on a Klipper printer: ejected parts, pellets, purge waste, spool or anything else, each with its description, its warning and error limits, its curve. |
| [Wear of the bed](bed_wear.md) *(a plugin)* | Map of the places of the bed already used by your prints. |
| [Objects one after the other](one_by_one.md) | Finishes each object of the plate before the next one: a failure only loses the object under way, and no strings between the parts. |
| [Print log](print_log.md) *(a plugin)* | Keeps every print followed here: date, printer, file, result, duration, filament and cost. |
| [Save time and material](what_if.md) | Really slices your plate with one setting changed at a time, and shows the time and the plastic saved, on the plate and on the whole series, with what it costs in quality. |
| [Drop one object during a print](skip_object.md) *(a plugin)* | One object came off the bed? |
| [Ejection by the print head](push_off.md) *(a plugin)* | Writes the transition that cools the bed, then pushes the parts off the front with the nozzle: a series without a belt nor any added hardware, on a Bambu Lab, a Prusa or a Klipper. |
| [Resume a failed print](resume_print.md) | From the height already printed, measured with a caliper: makes a G-code that goes on in place, or a plate with only the missing top, to glue. |
| [When a print is over](after_print.md) *(a plugin)* | A message on the computer, the light of a Bambu Lab printer turned off, a command sent to a Klipper printer. |

## Quality of the print

| Page | What it is |
| --- | --- |
| [Check before printing](print_check.md) | After the slicing, lists what often fails with its height: an island that starts in the air, a large overhang without support, a tall part on a small base. |
| [Settings of a material](material_own.md) | Lets a filament profile decide any setting of the retraction and of the process: a soft material pulls less, a slow one prints slower. |
| [Layer height drawn by hand](drawn_layers.md) | Draw how thick the layers are at each height of an object: thin where it is seen, thick elsewhere. |
| [Small contours slower](small_walls.md) | On a small circle the plastic is pulled inwards and has no time to cool: holes come out too small and oval. |
| [Bevelled seam](scarf.md) | On round and smooth walls, the line starts by rising from nothing and ends by thinning over its own start: no more vertical line to feel. |
| [Shrinkage of the material](shrinkage.md) | Prints the part larger by what the material loses when it cools down. |
| [Gradual slow-down on overhangs](overhang_steps.md) | Speed and fan follow the share of the line that hangs, by quarters, between those of the wall and those of an overhang. |
| [Size of the holes](holes.md) | Widens the holes alone, without touching the outside of the part, and only up to a diameter you choose. |
| [Exact height](exact_height.md) *(a plugin)* | A 10.1 mm part comes out at 10.1 mm, not 10.0 or 10.2: the last four layers share the difference. |
| [Curved top surfaces (non-planar)](curved_tops.md) *(a plugin)* | On gentle slopes, the last sheets follow the shape of the part instead of being cut in steps. |
| [Sloped Z hop](zhop_ramp.md) *(a plugin)* | The nozzle goes up while it moves instead of rising on the spot: fewer blobs, and less time lost with a slow Z axis. |
| [Extra length after a retraction](restart_extra.md) *(a plugin)* | Pushes a little more filament than was pulled back, to refill what leaked during the travel: lines that start with a hole, mostly with a large nozzle. |
| [Early stop at the end of the lines](coast.md) *(a plugin)* | Stops the extruder a little before the end of a line when the head then leaves: the pressure left in the nozzle finishes the line instead of leaking during the travel. |
| [Gradual changes of flow](even_flow.md) *(a plugin)* | Between a fast line and a slow one drawn without a stop, the fast one slows down little by little: no blob nor hollow where they meet. |
| [Slower as the part gets taller](tall_slow.md) *(a plugin)* | Above a height you choose, speeds and accelerations go down little by little. |
| [Layers of two colors in turn](mix_filaments.md) *(a plugin)* | Alternates the layers of two filaments in an object: from a distance, the eye sees a color between both. |

## Strength, supports and adhesion

| Page | What it is |
| --- | --- |
| [Brick layers](brick.md) *(a plugin)* | Every other inner wall is shifted up by half a layer, like bricks: the joints between the layers no longer line up. |
| [Settings by height](height_ranges.md) | Gives an object other settings between two heights: more walls around a screw, a denser foot, slower at the top. |
| [Settings zone](settings_zone.md) | A cube, cylinder or sphere that gives other settings to the part it crosses: more walls around a screw, a slower corner. |
| [Denser infill near the surfaces](dense_skin.md) *(a plugin)* | A light infill in the middle, a denser one along the walls or under the top surfaces: a part that bends works mostly near its skin, and a roof needs support close under it. |
| [Infill only under the ceilings](tree_infill.md) | Branches grow from the walls, only where a top face needs something under it; the rest stays hollow. |
| [Infill every few layers](thick_infill.md) *(a plugin)* | Thin layers for the walls, thick ones for the infill: it is printed once for two layers or more, with as much plastic. |
| [Brim at the corners only](brim_ears.md) | A part lifts by its corners: a disc on each of them holds almost as well as a whole brim, and is quicker to clean. |
| [Draft shield](draft_shield.md) *(a plugin)* | The skirt goes up with the parts and keeps the warm air around them: less warping and fewer cracks with ABS or ASA on an open printer. |
| [No support under the bridges](bare_bridges.md) | Leaves without support the spans held at both ends, up to a length you choose. |
| [Overhangs in arcs, without support](arc_overhangs.md) *(a plugin)* | Prints a flat overhang held on one side only without any support: each thread is an arc that leans on the previous one. |
| [Interlocking of two materials](interlock.md) *(a plugin)* | Two materials that do not stick to each other hold by their shape: around their border, bars of one cross bars of the other, inside the part. |
| [Raft](raft.md) | Prints a few wide layers under the parts and their supports, that come off afterwards: for a bed that is not flat, a small foot, or a material that lifts. |

## Making and changing parts

| Page | What it is |
| --- | --- |
| [Try only this zone](try_zone.md) *(a plugin)* | Cuts a box out of the part, a thread, a clip, an overhang, and puts it alone on a new plate with the same settings: a few minutes instead of a lost print. |
| [Pause to put something inside](inserts.md) *(a plugin)* | Finds the pockets that the print will close and pauses just before: put a nut, a magnet or a bearing, then resume. |
| [Parts larger than the bed](fit_bed.md) | When a part does not fit on the bed, offers to turn it, to shrink it, or to cut it into pieces with pins that center them. |
| [Cut with joints](cut_joints.md) | Cuts an object along an inclined plane and adds plugs, dowels, clips, holes or a dovetail to put it back together. |
| [Mesh simplification](simplify.md) *(a plugin)* | Removes the triangles that change nothing at the scale of a print: scans and very fine STL files slice faster and make lighter projects. |
| [Text and personalised series](lettering.md) | Engraves a text on the top of a part, or puts it in relief, in any font of the computer. |
| [Logo on a part](logo.md) | Engraves the logo of a customer on the top of a part, or puts it in relief, from an SVG, PNG or JPEG file. |
| [Photo to part](photo.md) *(a plugin)* | Turns a photo into a lithophane, a thin plate that shows the picture with a light behind it, or into a relief. |

## Printers and everyday use

| Page | What it is |
| --- | --- |
| [Set up my printer](tune_printer.md) | Seven small test plates in the right order: print one, say which is the best, the value goes in the profiles. |
| [Settings from another slicer](foreign_settings.md) | Opens a G-code, a 3MF project or an exported profile of Bambu Studio, OrcaSlicer, Creality Print or PrusaSlicer, and makes profiles of its print and filament settings. |
| [Measure](measure.md) | Click a hole for its diameter, two faces for the distance between them, two holes for the distance between their axes. |
| [Only the changed settings](only_changed.md) | A button next to the search shows only what you changed, on every tab at once. |
| [Round beds and other origins](bed_shape.md) | Deltas, and machines whose 0, 0 is not in the front left corner of the bed, such as the FlashForge printers. |
| [Klipper control](klipper_control.md) *(a plugin)* | Temperatures with their curves, moves, fans, speed and flow, macros, console and files of a Klipper printer. |
| [Other filament diameters and pellet heads](feed.md) | Filament of 1.75 mm, 2.85 mm or any other diameter, or a screw fed with pellets, whose flow is counted in mm³ per unit of E. |
| [Slicing in the background](background.md) *(a plugin)* | Slices the plate two seconds after your last change: the preview, the duration and the cost are ready when you open them. |
| [Flatness of the bed](bed_mesh.md) *(a plugin)* | Shows the last bed mesh of a Klipper printer in relief colors, with its highest and lowest points: is the bed straight, tilted or warped? |
| [Replacements and scripts after the slicing](gcode_steps.md) *(a plugin)* | Replaces texts in the G-code, written in the settings of the printer; then runs your own programs on each file saved or sent. |
| [Arcs in the G-code (G2, G3)](arcs.md) | Writes the curves as arcs: a much smaller file, that a slow connection or an old board follows without stopping. |
| [Binary G-code (.bgcode)](binary_gcode.md) | Saves a plate or a series as .bgcode, several times smaller: a Prusa MINI, MK4, XL or CORE One receives it faster. |

## Every setting

| Page | What it is |
| --- | --- |
| [Settings: Quality](settings-quality.md) | Every setting of this tab: what it does, its usual value, its limits. |
| [Settings: Strength](settings-strength.md) | Every setting of this tab: what it does, its usual value, its limits. |
| [Settings: Support](settings-support.md) | Every setting of this tab: what it does, its usual value, its limits. |
| [Settings: Speed](settings-speed.md) | Every setting of this tab: what it does, its usual value, its limits. |
| [Settings: Special](settings-special.md) | Every setting of this tab: what it does, its usual value, its limits. |
| [Settings: Several filaments](settings-multi.md) | Every setting of this tab: what it does, its usual value, its limits. |
| [Settings: Filament](settings-filament.md) | Every setting of this tab: what it does, its usual value, its limits. |
| [Settings: Printer](settings-printer.md) | Every setting of this tab: what it does, its usual value, its limits. |
| [Settings: Ejection](settings-ejection.md) | Every setting of this tab: what it does, its usual value, its limits. |
