<!-- words: ejection gcode between parts belt macro EJECT_PART snippet variable -->
[Documentation](index.md) › Several prints in a row

# Transition

The G-code between two parts: lift, wait for the bed to cool, take the part off, get ready for the next one.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

1. On the **Transition** page, choose a preset, or make one for each machine.
2. Replace `<SET_EJECTION_OR_PAUSE>` with your ejection, or with a pause to take the part off by hand. **Insert snippet** gives ready-made blocks: replace every `<SET_…>` value in them.
3. Type the **Measured duration of one transition**: the planning uses it.
4. **Test it cold, without a part**, the emergency stop within reach. Then with one small part.

## Three ways to take a part off

- **A belt:** the ejection assistant writes the transition and the matching Klipper `EJECT_PART` macro from the printer profile. It cools the bed until the part comes off, advances the belt to its next hole, then heats again.
- **The print head** pushes the part off: see [Ejection by the print head](push_off.md).
- **A scale** can then check that it came: see [Scales](scales.md).
- **Someone:** a pause, on Klipper or Marlin.

## Variables

They are replaced by the values of the part just printed:

| Variable | Value |
| --- | --- |
| `{PART_INDEX}`, `{PART_COUNT}` | number of the part, number of parts |
| `{PART_NAME}` | file name of the part |
| `{CYCLE}`, `{CYCLE_COUNT}` | current cycle, number of cycles |
| `{RELEASE_TEMP}` | release temperature, in °C |
| `{PART_HEIGHT}` | height, in mm |
| `{CONTACT_AREA}` | contact with the bed, in mm² |
| `{PART_MASS}` | mass of what is printed, in g, skirt and supports included |

The last four are for the parts sliced here. `{PART_MASS}` also works with a G-code that says `; filament used [g] = …`.

## Limits

- Check the positioning mode (`G90` / `G91`, `M82` / `M83`) at the end of your block.
- A transition that homes Z with a part on the bed is warned about: the nozzle can come down on it.
- The `EJECT_PART` macro has never run on a machine.
