<!-- words: BODYSTART BODYEND tag folder import PrusaSlicer Orca Bambu Cura serie.csv -->
[Documentation](index.md) › Several prints in a row

# G-code from other slicers

Chain files made elsewhere: PrusaSlicer, OrcaSlicer, Bambu Studio, Cura.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

1. **Import G-code** adds a folder: each file becomes a plate of the series.
2. Each file needs one line `; BODYSTART` before the part, and one line `; BODYEND` after it. The application can propose where, and write them in copies placed in `tagged/`.
3. The reliable way: add both lines once in the printer profile of your slicer. **Settings** → **G-code from other slicers** says where, and copies them.

A `serie.csv` in the folder gives the order, the quantities and the cycles.

## Limits

- Their speeds, temperatures and moves are not checked like those of the parts sliced here.
- All the files must be made for the same machine.
