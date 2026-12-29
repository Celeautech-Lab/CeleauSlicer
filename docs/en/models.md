<!-- words: import STL 3MF OBJ STEP move rotate scale mirror cut arrange support volume -->
[Documentation](index.md) › Prepare a plate

# Models and plates

Add, place, turn, size, copy and cut the parts.

> **Tested on the computer.** Nothing to print here: checked by automatic tests.

## Add

**Add models** (`Ctrl+I`), or drop the files on the window: STL, OBJ, 3MF (geometry and standard colors), STEP. A damaged mesh is repaired while slicing, and it is said: look at the preview.

A STEP or 3MF file with several solids asks whether they are one part or several objects.

## Place

- Drag a part on the bed, or type its position, rotation, size and scale in the **Object** tab.
- **Turn it with the mouse.** Three rings surround the selected part: blue around the height, red from left to right, green from front to back. They are the directions of the bed, whatever was turned before. The angle goes degree by degree and catches every 45°; `Shift` frees it. What becomes too steep to print without support turns orange while you turn.
- **Change its size with the mouse.** Pull a square at a corner of its top: the proportions stay, and the longest side goes millimeter by millimeter (`Shift`: any size).
- Nothing changes before the button is released; `Esc` gives up, `Ctrl+Z` goes back.

![A part and its rings](../../media/rings.png)

- **Lay on a face** (`F`): click the face that goes on the bed. **Auto-orient** looks for the side that leaves the least in the air.
- **Arrange** (`A`) places everything. When the plate is full, the rest goes on new plates.
- **Copies** share the settings of their object.

## Change

- Right click: mirror, cut at a height, split into objects, assemble into one part, export as STL.
- To cut along a slope with pins or clips: [Cut with joints](cut_joints.md). For a part that does not fit: [Parts larger than the bed](fit_bed.md).

## Plates

Each plate is one print. `+` adds one; the arrow beside it renames, duplicates or deletes the current one, and looks for the [fastest way to make a quantity](series.md).

## Limits

- What is outside the bed, overlaps another part, or is above the ejection height is said **before** slicing.
- A model drawn in inches comes out 25.4 times too small: set the scale to 2540 %.

## See also

[Brush and volumes](brush.md) · [Measure](measure.md) · [Mesh simplification](simplify.md)
