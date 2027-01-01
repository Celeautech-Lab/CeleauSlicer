<!-- words: mainsail fluidd moonraker temperature macro console jog home fan emergency stop babystep -->
[Documentation](index.md) › Printers and everyday use

# Klipper control

Temperatures with their curves, moves, fans, speed and flow, macros, console and files of a Klipper printer. Adds the Control page. Mainsail or Fluidd stay useful for the configuration and the updates.

> **Not tested on a real printer.** Only tried with simulated printers.

*A plugin: off until you turn it on in the Plugins page.*

## How to use it

1. Connect a Klipper printer on the **Printer** page, then open the **Control** page.
2. **Temperatures:** type a target, then **Set**. The curves show the last 20 minutes.
3. **Moves:** choose a step, then an axis. Look at the machine: nothing checks that the way is free.
4. **Macros:** those of your `printer.cfg`. Names that start with `_`, and macros that replace a command of Klipper, are hidden.
5. **Console:** what the printer says, and a line to type G-code.

## During a print

- Moves, homing and the start of another file are blocked.
- Speed, flow, fans and the height of the nozzle can be changed at once.
- A macro, a typed command or a temperature is asked once for each print.

## Emergency stop

It is on the **Printer** page too, even when this plugin is off. It cuts the motors and the heaters, without a question. Klipper must then be restarted, from the Control page. It goes through the network: the switch of the machine is safer.

## Limits

- Klipper with Moonraker only. The other printers are not changed.
- Not here: `printer.cfg`, updates, calibration curves, timelapse. **Open Mainsail** shows the page of the printer.
- The application must stay open to show something. The print does not need it.

## See also

<!-- see: connect scales bed_mesh skip_object -->
[Connect a printer](connect.md) · [Scales](scales.md) · [Flatness of the bed](bed_mesh.md) · [Drop one object during a print](skip_object.md)
