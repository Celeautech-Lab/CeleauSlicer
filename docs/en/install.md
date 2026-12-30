<!-- words: setup exe dmg mac macos apple gatekeeper new version update remove uninstall unknown publisher smartscreen -->
[Documentation](index.md) › Get started

# Install, update, remove

Windows, macOS and Linux. No account, no administrator rights.

> **Tested on Windows.** Tried by hand on Windows 11. The Linux and macOS versions were only checked by automatic tests, never on a real computer.

## Windows

1. Download `CeleauSlicer-Windows-x64-setup.exe` from the [Releases](https://github.com/Celeautech-Lab/CeleauSlicer/releases) page and run it.
2. Windows warns about an unknown publisher: the installer is not signed yet. **More info**, then **Run anyway**. GitHub shows the SHA-256 of each file: compare it with yours if you have a doubt (`Get-FileHash FILE` in PowerShell).
3. The application is in the Start menu, and `.celeau` files open with a double-click.

## macOS

macOS 15 or later, on a Mac with an Apple chip (M1 or later). **Never tried on a real Mac**, only by automatic tests on the machines of GitHub (macOS 15 and 26). The 3D view was only seen on macOS 15: their Macs with macOS 26 have no graphics card.

1. Download `CeleauSlicer-macOS-AppleSilicon.dmg`, open it, and drag CeleauSlicer to **Applications**.
2. Open it. macOS refuses the first time: Apple has not checked this application, which needs a paid developer account. Close the message, then **System Settings** → **Privacy & Security** → **Open Anyway**, at the bottom.
3. At the first connection to a printer, macOS asks whether CeleauSlicer may look for devices on your local network: allow it.

The shortcuts written `Ctrl` in this documentation use `Cmd`.

## Linux

**Never tried on a real computer**, only by automatic tests on Ubuntu 24.04.

Extract `CeleauSlicer-Linux-x64.tar.gz` and run `CeleauSlicer`. The 3D view needs OpenGL 3.3.

## Update

At its second opening, CeleauSlicer asks whether it may look for new versions. If you say yes, it asks GitHub once a day at most for the number of the latest one, and shows a line at the top of the window when there is a newer one. Nothing is sent about you or your parts; GitHub sees the Internet address of your computer, as any site does. To change your mind, or to look now: **Settings** → **About**.

Nothing is downloaded before you ask. In that line:

- **Windows: Download and install.** Once the file is there, **Install now** closes CeleauSlicer for about a minute, then opens it again with your series, saved or not. If a print is under way, it goes on, but CeleauSlicer does not follow it during that minute.
- **macOS and Linux: Download.** The file goes to your downloads. Close CeleauSlicer, then drag the new one to Applications and replace; on Linux, extract the new one in place of the old one.

The file is only kept if its SHA-256 is the one that GitHub gives for it. That finds a damaged file; it does not replace a signature, which the installer does not have yet.

By hand, or from a version before 1.3.0: run the newer installer over the old one, with CeleauSlicer closed. Your settings and your profiles always stay.

If Windows says that the program is running although its window is closed, an AI application is holding it: see [Print by talking to an AI](assistant.md).

## Remove

Windows Settings → Applications → CeleauSlicer; on a Mac, drag it from Applications to the Trash. Your settings and profiles are left in your configuration folder: **Settings** → **Storage** shows where, to delete it by hand.

## Language

English at the first start. French, or the language of the system: **Settings** → **Appearance**.
