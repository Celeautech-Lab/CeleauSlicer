<img src="assets/icon/app_icon.svg" width="96" alt="">

# CeleauSlicer

[Français](README.fr.md)

A slicer for FDM 3D printers, made for **printing in series**: prepare plates, slice them, and chain them into one continuous G-code that takes each part off the bed before the next one. It is also a complete slicer for a single part.

No cloud and no account. The only connections are the ones that you open to your own printers, on your local network; and, if you say yes, a look once a day at the number of the latest version. Windows, macOS and Linux, in English or French.

> **Status: 1.4.0. No part has been printed with it yet.** The G-code is checked by calculation (volume, geometry, speeds, collisions with what is printed), not on a machine. Print a simple part first, and stay beside the emergency stop. [Tell us how it went](https://github.com/Celeautech-Lab/CeleauSlicer/issues/new/choose): it is what this project needs most.

![The Prepare page](media/prepare.png)

## What it does

- **Slices** STL, 3MF, OBJ and STEP, with what you expect from a slicer: supports, variable width walls, 16 infill patterns, seam and support brushes, modifier volumes, several filaments, arcs, a preview layer by layer. [Everything it does](docs/en/features.md)
- **Prints in series:** order, quantities, cycles, ejection between the parts, a number on each piece, cost per piece, print again only the parts that failed. [Series](docs/en/series.md)
- **Simple mode:** say what each part is for (decoration, prototype, strong part, part that fits…), and the settings follow, with the reason of each one. All the settings are one click away.
- **Talks to your printer** on the local network: Klipper, Bambu Lab, Prusa, Creality, Elegoo, FlashForge, Duet, OctoPrint. [Printers](docs/en/connect.md)
- **Plugins:** what only serves some people is off until they turn it on. 36 come with it (engineer mode, non-planar surfaces, print queue, spools, scales…), and you can [write yours](docs/en/plugins.md) in Python.
- **Prepares a print from a chat** with Claude, ChatGPT, Gemini or another AI, if you allow it. [Print by talking to an AI](docs/en/assistant.md)

| Simple mode | Preview |
| --- | --- |
| ![Simple mode: the use of each part](media/simple.png) | ![Preview of the toolpaths](media/preview.png) |

## Install

Files are on the [Releases](https://github.com/Celeautech-Lab/CeleauSlicer/releases) page, where GitHub shows the SHA-256 of each one.

- **Windows:** run `CeleauSlicer-Windows-x64-setup.exe`. It installs for you alone, without administrator rights. To update, run the newer one: your settings and profiles stay. It is not signed yet, so Windows warns about an unknown publisher.
- **macOS** 15 or later, Apple Silicon: open `CeleauSlicer-macOS-AppleSilicon.dmg` and drag CeleauSlicer to Applications. Apple has not checked it, so macOS refuses the first opening: [how to allow it](docs/en/install.md#macos).
- **Linux:** extract `CeleauSlicer-Linux-x64.tar.gz` and run `CeleauSlicer`.

> **The macOS and Linux versions were never tried on a real computer**, only by automatic tests on the machines of GitHub. The Windows version was used by hand. If you try one of the two others, [tell us how it goes](https://github.com/Celeautech-Lab/CeleauSlicer/issues/new/choose).

## First print

1. **Describe your printer.** No machine is preset. Best way: open a G-code or a project made for it by the slicer that you already use (Bambu Studio, OrcaSlicer, Creality Print, PrusaSlicer). Sizes and start and end G-codes are read from your file. Or type the values.
2. **Add a small part** you know well, choose the filament, press **Slice plate**.
3. **Read the preview**, layer by layer, and the G-code at the start of the file.
4. **Export the plate**, print it, and stay beside the machine for the first layers.

The profiles are starting points, not tuned settings: **Set up my printer…** goes through the test pieces in the right order.

## Documentation

**[Contents](docs/en/index.md)** ([français](docs/fr/index.md)): guides, one page for each function, every setting, and [what was really tested](docs/en/status.md). It is also in the application, without a connection: **Help** tab, small **?** beside the titles, `Ctrl` + click or `F1` elsewhere.

## Take part

Tried it on a real printer? Found a bug? [Open an issue](https://github.com/Celeautech-Lab/CeleauSlicer/issues/new/choose). A security problem goes to [the address in SECURITY.md](SECURITY.md), not in an issue. For code, read [CONTRIBUTING.md](CONTRIBUTING.md) first: a plugin needs nobody's permission, a change here needs an agreement.

## License

**Source-available**, under the [PolyForm Noncommercial License 1.0.0](LICENSE): free for personal and noncommercial use. Commercial use needs a written agreement: Antoine Navarro EI (CeleauTech), [celeautech.contact@gmail.com](mailto:celeautech.contact@gmail.com). A plugin belongs to its author, under the license that they choose: [LICENSE-PLUGINS.md](LICENSE-PLUGINS.md).

```
Required Notice: Copyright (c) 2026 Antoine Navarro EI
```

The slicing engine was written from geometry and published algorithms. It contains no code from Slic3r, PrusaSlicer, Bambu Studio, OrcaSlicer or Cura.

| Component | License |
| --- | --- |
| Clipper2, Boost.Polygon (in the engine) | Boost Software License 1.0 |
| Qt / PySide6 | LGPL-3.0-only, separate libraries |
| Open CASCADE Technology (STEP) | LGPL-2.1-only with Open CASCADE Exception, separate libraries |
| OCP bindings | Apache-2.0 |
| NumPy, PyOpenGL | BSD-3-Clause |

Details: [THIRD_PARTY_NOTICES.txt](assets/licenses/THIRD_PARTY_NOTICES.txt). The names of the other products belong to their owners; this project is not linked to them.
