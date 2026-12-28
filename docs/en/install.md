<!-- words: setup exe zip update remove uninstall unknown publisher smartscreen -->
[Documentation](index.md) › Get started

# Install, update, remove

Windows and Linux. No account, no administrator rights, nothing sent.

> **Tested on Windows.** Tried by hand on Windows 11, and by automatic tests on Windows and Linux.

## Windows

1. Download `CeleauSlicer-Windows-x64-setup.exe` from the [Releases](https://github.com/Celeautech-Lab/CeleauSlicer/releases) page and run it.
2. Windows warns about an unknown publisher: the installer is not signed yet. **More info**, then **Run anyway**. GitHub shows the SHA-256 of each file: compare it with yours if you have a doubt (`Get-FileHash FILE` in PowerShell).
3. The application is in the Start menu, and `.celeau` files open with a double-click.

The `.zip` is the same application without installation: extract it where you want.

## Linux

Extract `CeleauSlicer-Linux-x64.tar.gz` and run `CeleauSlicer`. The 3D view needs OpenGL 3.3.

## Update

Run the newer installer over the old one, with CeleauSlicer closed. Your settings and your profiles stay.

If Windows says that the program is running although its window is closed, an AI application is holding it: see [Print by talking to an AI](assistant.md).

## Remove

Windows Settings → Applications → CeleauSlicer. Your settings and profiles are left in your configuration folder: **Settings** → **Storage** shows where, to delete it by hand.

## Language

English at the first start. French, or the language of the system: **Settings** → **Appearance**.
