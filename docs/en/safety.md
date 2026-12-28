<!-- words: danger fire emergency stop unattended collision warranty -->
[Documentation](index.md) › Good to know

# Safety

What this software checks, what it cannot know, and how to try something new without breaking a machine.

## What is checked

- the parts are inside the bed, do not overlap, and stay under the height limits;
- the nozzle never goes into what is already printed, on the finished path of the parts;
- the temperatures and the speeds stay in the limits of the profiles;
- the G-code is read back: volume, modes, retractions.

## What nobody checks for you

- **Your start, end and transition G-code**, the macros of your printer, your scripts.
- **The bed:** a part left on it can break the machine. A camera helps, it does not replace a look.
- **The strength of a part.** Never trust the safety of someone to it: climbing, vehicles, lifting, pressure, mains electricity, medical use, toys of small children.
- **Food:** printed layers hold bacteria, and filaments and nozzles are rarely certified.

## Try something new, in this order

1. Read the G-code, and the preview.
2. Without a part, cold, the nozzle high.
3. With a small part, a hand on the power switch.
4. Then only, longer.

## Printing without anyone near

A series, a queue, an ejection or an AI can start a print while nobody is there. A 3D printer heats to more than 200 °C: keep a smoke detector near it, nothing that burns around it, and do not leave a machine alone before you trust it.

## No warranty

The software is given as it is, under its [license](../../LICENSE). You are responsible for what your machine does.
