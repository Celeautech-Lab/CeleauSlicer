<!-- words: terminal cli batch script source build compile slice without window -->
[Documentation](index.md) › Good to know

# Command line and sources

Slice without the window, and run the application from its source code.

> **Tested on the computer.** Nothing to print here: checked by automatic tests.

## Slice without the window

```bash
python src/main.py slice part.step -o part.gcode --printer "My printer" --filament "Generic PETG" --set infill_density=30
python src/main.py slice part.stl -o part.gcode --firmware klipper --set bed_x=220 --set bed_y=220 --set bed_z=250 --set nozzle_diameter=0.4
python src/main.py slice part.stl --copies 4 -o job.celeau
python src/main.py slice base.stl logo.stl -o part.gcode --assemble --extra-filament "Generic PLA:#D62728"   # body 2 = filament 2
python src/main.py build job.celeau -o series.gcode --cycles 5
python src/main.py build job.celeau -o rest.gcode --parts 37-
python src/main.py check FOLDER                    # folder of tagged G-code files
python src/main.py generate FOLDER -o series.gcode
```

With the installed application, replace `python src/main.py` with `CeleauSlicer`.

## Run from source

Python 3.12 or newer, CMake and a C++17 compiler (Visual Studio Build Tools on Windows, Xcode tools on macOS, g++ or clang on Linux).

```bash
git clone https://github.com/Celeautech-Lab/CeleauSlicer.git
cd CeleauSlicer
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
python build_engine.py
python src/main.py
```

- Tests: `python -m unittest discover -s tests`
- Standalone application: `python -m pip install -r requirements-build.txt`, then `python build_exe.py`
- This documentation: `python tools/docs.py` refreshes the lists, the tables of settings and the pages of the plugins

## Limits

- macOS: built and tried by automatic tests only, for Apple Silicon. Nobody has used it by hand yet. No version for the Macs with an Intel processor.
