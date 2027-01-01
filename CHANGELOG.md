# Changelog

## 1.4.0 — 1 January 2027

Nothing changed in the G-code. Two new plugins, off until you turn them on, and only for Klipper printers. **Only tried with simulated printers.**

- **Klipper control:** temperatures with their curves, moves, fans, speed and flow, macros, console and files, in a new page. Moves are blocked during a print.
- **Scales:** as many scales as you want on the printer (ejected parts, pellets, purge waste, spool…), each with its description, limits, alerts and curve. A series can wait until the part is on the scale. It needs CeleauGuard, a service for the printer that is **not published yet**.
- **Emergency stop** on the Printer page, for Klipper.
- **Transition:** variable `{PART_MASS}`, and a block that waits for the scale.
- **Empty bed check** and the scale work together: both must agree before the series goes on.
- **Weigh the parts** can read the masses from the scale.
- **Corrected:** a pause or a resume whose macro takes more than six seconds was shown as an error, although Klipper had obeyed.

## 1.3.0 — 30 December 2026

Nothing changed in the G-code.

- **Updates in one click on Windows:** the line that announces a newer version now downloads it, checks it, and installs it when you say so. CeleauSlicer closes for about a minute, then opens again with your series.
- **macOS and Linux:** the same button puts the file in your downloads, checked too. You replace the application yourself.
- Nothing is downloaded before you ask. The file must have the SHA-256 that GitHub gives for it, otherwise it is deleted.

## 1.2.1 — 30 December 2026

Nothing changed in the G-code. Found by using 1.2.0 on a real Windows computer:

- The names of the buttons in Settings → About → Licenses were cut.
- The settings of one object had almost no room under its sizes: the printer and the filament take one line there.
- The star that adds a setting to the favorites also shows from the name of the setting.
- The guide follows you if you slice before it asks. Enter goes to the next step, Escape stops it.

## 1.2.0 — 30 December 2026

Nothing changed in the G-code.

- **New versions:** if you say yes, CeleauSlicer looks once a day for a newer version and says it at the top of the window. It installs nothing, and sends nothing about you or your parts. Settings → About to change your mind or to look now.
- **macOS**, for Macs with an Apple chip. Only tried by automatic tests: tell us how it goes.
- **Linux:** the package carried two libraries under the GPL that Python can use, GNU readline and GDBM. CeleauSlicer never used them, and they are gone. GTK and GLib are no longer carried either: the window to open a file is the one of Qt. The licenses of all that is carried are in the folder `licenses`.
- **Windows:** the installer only. The `.zip` did the same with less: no `.celeau` files opened by a double-click, no update.

## 1.1.0 — 29 December 2026

Easier to find one's way. Nothing changed in the G-code.

- **Its own icon:** the CeleauTech mark being printed. It is no longer the one of our other applications.
- **First opening:** choice of the language, of a simple or complete interface, and a guide in the real window, from the printer to the file to print. It can be started again from the Help tab.
- **Turn and resize a part with the mouse:** rings and corners around the selected part, with the angle or the size written beside the mouse.
- **What you are changing is said:** the whole series, a plate, or a part by its name, with a button to go from one to the other. A click beside the parts goes back to the settings of everything.
- **Favorites:** a first tab with the settings that change most often, and a star on each setting to put yours there.
- **More room for the settings** on small screens: printer, filament and profile fold on one line.
- **Names under the icons of the menu**, and only the tools that can be used now.
- **Corrected:** a turn of 90° around X or Y from the menu now follows the bed even on a part turned before; “RepRap (Duet)” was cut in the description of the printer; the buttons of the simple mode overlapped on a small screen.

## 1.0.0 — 28 December 2026

First public version. **No part has been printed with it yet**, and the connections were only tried on simulated printers.

- **Slicer:** engine written for this project (variable width walls, 16 infill patterns, tree and normal supports, bridges, adaptive layers, arcs, seam and support brushes, modifier volumes); STL, 3MF, OBJ and STEP; preview by line type, speed, flow and layer time; undo; settings for the series, a plate or an object.
- **Series:** plates chained in one G-code with a transition that takes the parts off the bed, quantities, cycles, numbers in relief, pauses for a check, parts to print again, planning, production sheet, cost per piece, ejection assistant and warnings. It continues [Series-3D-printing-sequencer](https://github.com/Celeautech-Lab/Series-3D-printing-sequencer), whose functions are all here. A `.celeau` file reopens the whole series as it was.
- **Simple mode:** the use of each part decides its settings, with the reason of each one.
- **Printers:** described by you or read in a file made for them; local connections to Klipper, Bambu Lab, Prusa, Creality, Elegoo, FlashForge, Duet and OctoPrint; `.gcode.3mf` for Bambu Connect or a card; nozzles up to 25 mm, other filament diameters, pellet heads, deltas.
- **Several filaments** in one part, for AMS-like changers, tool changers, or by hand.
- **Tuning:** 13 test benches and a free grid of two settings, “Set up my printer” in the right order, 15 generic materials and your own.
- **Plugins:** 34 come with it, off until you turn them on: engineer mode (test bars, material sheets, plans of experiments), non-planar surfaces, print queue, spools… Others can be installed, or written with a small public interface (version 1, experimental).
- **Print by talking to an AI**, off by default: Claude, ChatGPT, Gemini and other MCP clients, or an order to paste for those that have no connection.
- **Help tab:** the whole documentation inside the program, offline, in English and French, with a search. A “?” or Ctrl + click opens the right page from any menu, setting or plugin, and each page says what was really tested.
- **Everyday use:** English or French, light or dark, installer for Windows, all the profiles in one file, command line.

What each experimental function does and its limits: [docs/en/features.md](docs/en/features.md).
