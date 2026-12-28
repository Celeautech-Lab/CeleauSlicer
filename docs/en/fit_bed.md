<!-- words: too large split pieces pins glue -->
[Documentation](index.md) › Making and changing parts

# Parts larger than the bed

When a part does not fit on the bed, offers to turn it, to shrink it, or to cut it into pieces with pins that center them. Also in the menu More.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*Always there.*

![A part cut into three pieces with pins](../../media/fit-bed.png)

## How to use it

When a part does not fit, a window offers to **turn it**, **shrink it**, or **cut it into pieces** with pins that center them. Also in **More** → **Cut to fit the bed…**.

1. Choose the number of pieces in X, Y and Z, the pins and their clearance.
2. Each plane slides to where the pins hold best.
3. The pieces go on as many plates as needed. The loose pins are printed first, so that you can try the fit.

## Limits

- The pieces have to be glued: the pins only center them. The strength of the joint is not calculated.

## See also

<!-- see: cut_joints models -->
[Cut with joints](cut_joints.md) · [Models and plates](models.md)
