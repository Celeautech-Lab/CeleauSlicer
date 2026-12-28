<!-- words: project save open archive zip format recovery -->
[Documentation](index.md) › Several prints in a row

# The .celeau file

One file holds the whole series, and reopens it exactly as it was left.

> **Tested on the computer.** Nothing to print here: checked by automatic tests.

It keeps the models, the copies, the places, the settings of the three levels, the profiles, the order, the quantities, the cycles, the transition and the sliced G-code. It opens on another computer too.

It is a ZIP archive: `project.json`, `meshes/`, `gcode/`. It contains no path of your computer, no address and no key.

- `Ctrl+S` saves, `Ctrl+O` opens. A double-click on the file opens it as well, with the Windows installer.
- The open series is also kept every two minutes: after a crash, it is proposed at the next start.

## Limits

- It holds your models: only share it if you may share them.
- A series made with a plugin that is not here says so. If you save it, the settings of this plugin are lost.
- A file made by a newer version is refused.
