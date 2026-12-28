<!-- words: spool inventory stock filament left moonraker -->
[Documentation](index.md) › Production in series

# Spools (Spoolman)

Links each filament to a spool of your Spoolman server: warns when the spool is too short for the series, and takes off what each print used. Local network only.

> **Not tested on a real printer.** Only tried with simulated printers.

*A plugin: off until you turn it on in the Plugins page.*

## How to use it

1. Give the address of your Spoolman server in **Settings** → **Spools (Spoolman)** (port 7912 by default).
2. On the plate, open **More** → **Spools…** and link each filament of the series to a spool.
3. Before a series, the software says when a spool is too short.

What a print used is taken off once: by Moonraker when it is linked to Spoolman, otherwise from here.

## Limits

- Local network only. Only the address and the choice of the spools are kept, on this computer.
- Spoolman is another free program, to install by yourself.

## See also

<!-- see: print_log profiles -->
[Print log](print_log.md) · [Profiles](profiles.md)
