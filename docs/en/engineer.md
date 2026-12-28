<!-- words: lab test bars tension bending strength material sheet modulus tolerance interval -->
[Documentation](index.md) › Engineer mode

# Engineer mode

The Lab page: test bars for a material and its measured strength, plans of experiments, the history of what was printed and the tests made on real parts. Gives settings for the strength you ask for.

> **Not tested with real bars.** The statistics were compared with statsmodels and SciPy. No bar was printed nor broken.

*A plugin: off until you turn it on in the Plugins page.*

A plugin: turn it on in the **Plugins** page, and restart. It adds the **Lab** page.

## Test a material

1. **{Test bars of a material}:** tension and bending in three directions, and a series that varies the walls and the infill, sliced with your own profiles.
2. Print them, measure the width and the thickness of each bar, break them.
3. Type the forces, or read the text export of the testing machine.

The **material sheet** then gives the mean, the spread, the ratio between the layers and inside them, the modulus (bending, or tension with an extensometer), and a **design value**: 90 % of the bars are stronger, with 95 % confidence.

## Ask for a strength

The sheet proposes the walls and the infill for the strength that you want. Tests on real parts refine it.

## History

The settings behind every part number, and the tests made on real parts.

## Limits

- A sheet only holds for the machine, the filament and the settings that printed the bars, under a short static load.
- It is not a certification, and nothing predicts the strength of a part yet.
- A tension bar standing on its side needs supports: sand their marks before the test.

## See also

[Plans of experiments](experiments.md)
