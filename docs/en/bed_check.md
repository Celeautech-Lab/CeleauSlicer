<!-- words: camera part left ejection empty bed vision spaghetti -->
[Documentation](index.md) › Production in series

# Empty bed check

After each ejection, compares the picture of the camera with an empty bed. Empty: the series goes on by itself. Otherwise the printer stays paused and you are told. On the Printer page, under the camera.

> **Not tested with a real camera.** Only tried with made-up pictures and a simulated printer.

*A plugin: off until you turn it on in the Plugins page.*

## How to use it

1. Connect a Klipper printer whose camera is declared in Mainsail or Fluidd.
2. On the **Printer** page, under the camera, open **Empty bed check**.
3. Draw the zone to watch: the bed only, nothing that moves behind it.
4. With the bed empty and the head parked as in a pause of the series, press **The bed is empty: learn it**. Do it again with another light.
5. Put your smallest part on the bed, in the color that shows the least. It must be seen: until then, the check cannot be turned on.

During a series, the printer pauses after each ejection. The series resumes only if the picture looks like an empty bed.

## Limits

- Klipper only: the others do not tell where they are in the file.
- In doubt, the printer stays paused. A false alarm costs time; a part left on the bed can break the machine.
- With a [scale](scales.md) under the parts, both must agree before the series goes on.
- It stops watching when the application is closed: the printer then stays paused at the next part.

## See also

<!-- see: belt_peel print_queue skip_object -->
[Thinnest part for the belt](belt_peel.md) · [Print queue](print_queue.md) · [Drop one object during a print](skip_object.md)
