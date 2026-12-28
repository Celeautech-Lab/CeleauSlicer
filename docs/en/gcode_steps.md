<!-- words: post processing script find replace regex -->
[Documentation](index.md) › Printers and everyday use

# Replacements and scripts after the slicing

Replaces texts in the G-code, written in the settings of the printer; then runs your own programs on each file saved or sent. The programs stay on this computer: never written in a profile nor in a series.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*A plugin: off until you turn it on in the Plugins page.*

## How to use it

- **Replacements:** in the settings of the printer, group **G-code**, one on each line: `what to find --> what to write`. Between slashes, it is a regular expression: `/^M106 S(\d+)$/ --> M106 P1 S\1`.
- **Scripts:** in **Settings** → **Scripts after the slicing**, your own programs, run on each G-code file saved or sent.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="gcode_replace"></a>**Replacements**<br>`gcode_replace` | One on each line: what to find --> what to write. Between slashes, it is a regular expression: /^M106 S(\d+)$/ --> M106 P1 S\1. Applied to the whole file of each plate. | — |  |
<!-- /settings -->

## Limits

- What they write is not checked: read the G-code before the first print.
- The programs stay on this computer: they are never written in a profile nor in a series.

## See also

<!-- see: printer safety -->
[Describe your printer](printer.md) · [Safety](safety.md)
