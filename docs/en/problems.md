<!-- words: error message troubleshooting faq does not start slow stringing warping -->
[Documentation](index.md) › Good to know

# Problems and messages

What a message means, and what to try.

## Before slicing

| Message | What to do |
| --- | --- |
| outside the bed | move the part, **Arrange** (`A`), or [cut it to fit](fit_bed.md) |
| overlaps another object | **Arrange**, or move one of them |
| … mm high, the printer stops at … | lay the part down, scale it, or correct the height in the printer settings |
| above the ejection limit | the head could hit the part during the ejection: lower part, or another transition |
| Lines of … mm are too wide for a nozzle of … mm | set the line widths to `auto`, or choose a profile made for your nozzle |
| Spiral vase: keep a single object on the plate | one object for each plate in this mode |
| Made with the plugin “…”, which is not here | install it, or save without it: its settings are then lost |

## The slicing stops

- **A value is unknown in a macro:** the start G-code read in your file asks for something that this software does not know. Its name is in the message: replace it with a number, in the printer settings.
- **A plugin failed:** its name is in the message. Turn it off to slice without it.

## The window

- **The 3D view is empty or black:** update the driver of the graphics card. OpenGL 3.3 is needed.
- **It does not start any more after a plugin:** start it again, the plugins are left out. Or `CeleauSlicer --no-plugins`.
- **Windows refuses to delete or update the program:** an AI application is holding it. See [Print by talking to an AI](assistant.md).

## The printer does not answer

1. Same network, right address? Try it in a web browser.
2. Bambu Lab: LAN Only **and** Developer Mode must be on, and the access code is the one shown now.
3. Then see [Connect a printer](connect.md).

## The print is not good

| What you see | First thing to try |
| --- | --- |
| The part comes off the bed | clean the bed, first layer slower and closer, brim or [raft](raft.md) |
| Threads between the parts | dry the filament, then the stringing [bench](benches.md) |
| Holes too small | [Size of the holes](holes.md) |
| Corners that lift | brim, [draft shield](draft_shield.md), an enclosure |
| Gaps between the lines | the flow bench, then [Weigh the parts](weigh_parts.md) |
| Blobs at the corners | the pressure advance bench |

## Tell us

A message that is not clear, a crash, a bad G-code: [open an issue](https://github.com/Celeautech-Lab/CeleauSlicer/issues/new/choose), with the smallest `.celeau` file that shows it.
