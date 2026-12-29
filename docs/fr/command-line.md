<!-- words: terminal cli script source compiler trancher sans fenêtre -->
[Documentation](index.md) › Bon à savoir

# Ligne de commande et sources

Trancher sans la fenêtre, et lancer l'application depuis son code source.

> **Testé sur l'ordinateur.** Rien à imprimer ici : vérifié par des tests automatiques.

## Trancher sans la fenêtre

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

Avec l'application installée, remplacez `python src/main.py` par `CeleauSlicer`.

## Lancer depuis les sources

Python 3.12 ou plus récent, CMake et un compilateur C++17 (Visual Studio Build Tools sur Windows, outils Xcode sur macOS, g++ ou clang sur Linux).

```bash
git clone https://github.com/Celeautech-Lab/CeleauSlicer.git
cd CeleauSlicer
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
python build_engine.py
python src/main.py
```

- Tests : `python -m unittest discover -s tests`
- Application autonome : `python -m pip install -r requirements-build.txt`, puis `python build_exe.py`
- Cette documentation : `python tools/docs.py` met à jour les listes, les tableaux de réglages et les pages des plugins

## Limites

- macOS : construit et essayé par des tests automatiques seulement, pour les puces Apple. Personne ne l'a encore utilisé à la main. Pas de version pour les Mac à processeur Intel.
