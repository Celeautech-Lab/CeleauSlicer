"""Plugin used by the build: checks that a packaged application gives a plugin what docs/en/plugins.md promises."""

import colorsys  # noqa: F401 - none of these is used by CeleauSlicer itself
import csv  # noqa: F401
import email.mime.text  # noqa: F401
import fractions  # noqa: F401
import http.server  # noqa: F401
import sqlite3  # noqa: F401
import statistics  # noqa: F401
import urllib.request  # noqa: F401
import wave  # noqa: F401
import xml.etree.ElementTree  # noqa: F401

import numpy  # noqa: F401
from PySide6.QtWidgets import QLabel

from celeau_plugin import number

ID = "build_check"
TITLE = "Build check"
TIP = "Only for the build."
VERSION = "1"
AUTHOR = "CeleauTech"
LICENSE = "MIT"
API = 1
SETTINGS = [number("a", "A", 1, 0, 2)]


def start(app):
    app.add_page("Check", QLabel(f"{app.plate.name}"))
