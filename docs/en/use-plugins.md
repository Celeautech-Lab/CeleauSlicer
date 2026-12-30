<!-- words: plugin install turn on switch off trust remove no-plugins -->
[Documentation](index.md) › Plugins and AI

# Use plugins

What only serves some printers, some trades or some tastes is off until you turn it on.

> **Tested on Windows.** Tried by hand on Windows 11. The Linux and macOS versions were only checked by automatic tests, never on a real computer.

![The Plugins page](../../media/plugins.png)

- **Useful for you** proposes those that suit your printer and the open series.
- Turn a switch on, then **Restart now**: the open series comes back as it was.
- The **?** beside each one opens its page.

34 come with the application. The search of the settings says when what you look for is in one that is off.

## Plugins of other people

**Install a plugin…** reads the file without running it, then shows who made it, under which license, what it does and what its code seems to use. A plugin has **your rights on your computer**, and nobody checks it here: only install one if you know where it comes from.

## When something goes wrong

- A plugin that fails is named, on this page.
- After a start that did not end, the next one leaves them all out. You can ask for it: `CeleauSlicer --no-plugins`.
- A file that changed since you installed it is not loaded.

## Limits

- A plugin that is off keeps its settings and its warnings in a series that uses them: turning off a button never changes a part in silence.
- What a plugin adds to the G-code is refused if it heats more than the profile, leaves the bed or homes the printer. This is against mistakes, not against malice.

## See also

[Write a plugin](plugins.md)
