"""Viewer script loaded with the package."""

from __future__ import annotations

from importlib.resources import files

SCRIPT = files("pytest_junit_viewer").joinpath("viewer.js").read_text(encoding="utf-8")
