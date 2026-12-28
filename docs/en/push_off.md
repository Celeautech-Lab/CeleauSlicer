<!-- words: eject with nozzle head A1 P1S no hardware ram -->
[Documentation](index.md) › Production in series

# Ejection by the print head

Writes the transition that cools the bed, then pushes the parts off the front with the nozzle: a series without a belt nor any added hardware, on a Bambu Lab, a Prusa or a Klipper. Menu More. To try cold and without a part first.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*A plugin: off until you turn it on in the Plugins page.*

## How to use it

1. Open **More** → **Eject with the print head…** and fill the values: temperature to wait for, height, speed, how far to push.
2. Read the text. It is a transition like the others: use it as it is, or copy it and change it.
3. **Try it cold, without a part, a hand on the power switch.** Then with one small part.

## Limits

- The head is used as a ram: nothing may stand in front of the bed.
- A part that holds too well can bend the head or make the axes lose steps.

## See also

<!-- see: transition belt_peel safety -->
[Transition](transition.md) · [Thinnest part for the belt](belt_peel.md) · [Safety](safety.md)
