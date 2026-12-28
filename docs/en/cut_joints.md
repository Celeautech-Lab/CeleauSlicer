<!-- words: cut plane dowel plug snap dovetail connector -->
[Documentation](index.md) › Making and changing parts

# Cut with joints

Cuts an object along an inclined plane and adds plugs, dowels, clips, holes or a dovetail to put it back together. Select an object, then menu More.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*Always there.*

![Cut with plugs](../../media/cut.png)

## How to use it

1. Select an object, then open **More** → **Cut with joints…**.
2. Set the plane: height, tilt, direction. Choose the joint: plugs, dowels, clips, holes or a dovetail.
3. Click in the section to add a joint, on a joint to remove it. **Place them** does it for you.

## Limits

- The clearance depends on your printer: print a small test first.
- The bulge of a clip is limited so that its foot bends by 1.5 % at most, from the formula of a beam. A clip printed standing up breaks along its layers.

## See also

<!-- see: fit_bed try_zone models -->
[Parts larger than the bed](fit_bed.md) · [Try only this zone](try_zone.md) · [Models and plates](models.md)
