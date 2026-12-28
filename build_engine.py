#!/usr/bin/env python3
"""Compile the C++ engine into engine/build (needs CMake and a C++17 compiler)."""
import subprocess
from pathlib import Path

ENGINE = Path(__file__).resolve().parent / "engine"

if __name__ == "__main__":
    subprocess.run(["cmake", "-S", str(ENGINE), "-B", str(ENGINE / "build"), "-DCMAKE_BUILD_TYPE=Release"], check=True)
    subprocess.run(["cmake", "--build", str(ENGINE / "build"), "--config", "Release", "--parallel"], check=True)
