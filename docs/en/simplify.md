<!-- words: decimate triangles scan heavy STL -->
[Documentation](index.md) › Making and changing parts

# Mesh simplification

Removes the triangles that change nothing at the scale of a print: scans and very fine STL files slice faster and make lighter projects. Select an object, then menu More.

> **Tested on the computer.** Nothing to print here: checked by automatic tests.

*A plugin: off until you turn it on in the Plugins page.*

## How to use it

1. Select an object, then open **More** → **Simplify the mesh…**.
2. Choose the largest difference with the model. Below 0.01 mm, nothing is lost: a printer is rarely more exact.

## Limits

- The paint of the object (supports, seam, colors) is not kept.

## See also

<!-- see: models -->
[Models and plates](models.md)
