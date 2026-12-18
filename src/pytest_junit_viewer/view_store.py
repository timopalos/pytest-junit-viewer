"""View settings that survive a reinstall of this package.

The file stores, for each property name, whether the page shows or hides it.
It does not store property values. It lives under the user profile, not in
the package directory and not in browser storage.

Windows: ``%USERPROFILE%\\.pytest-junit-viewer\\view.json``
Other systems use the same path under the home directory.
"""

from __future__ import annotations

import json
from pathlib import Path

VIEW_DIR_NAME = ".pytest-junit-viewer"
VIEW_FILE_NAME = "view.json"
VISIBILITY = frozenset({"shown", "hidden"})


def view_path(home: Path | None = None) -> Path:
    root = Path.home() if home is None else Path(home)
    return root / VIEW_DIR_NAME / VIEW_FILE_NAME


def empty_view() -> dict[str, dict[str, str]]:
    return {"properties": {}}


def normalize_view(payload: object) -> dict[str, dict[str, str]]:
    """Keep shown/hidden flags. Drop property values and any other fields."""
    properties: dict[str, str] = {}
    source = payload.get("properties") if isinstance(payload, dict) else None
    if not isinstance(source, dict):
        source = {}
    for name, visibility in source.items():
        if not isinstance(name, str) or not name.strip():
            continue
        if visibility in VISIBILITY:
            properties[name] = visibility
    return {"properties": properties}


def load_view(path: Path | None = None) -> dict[str, dict[str, str]]:
    target = view_path() if path is None else Path(path)
    if not target.is_file():
        return empty_view()
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return empty_view()
    return normalize_view(payload)


def save_view(payload: object, path: Path | None = None) -> dict[str, dict[str, str]]:
    """Merge explicit shown/hidden updates into the existing file.

    Keys omitted from ``payload`` stay as they were. Install, upgrade, and
    starting the viewer do not call this.
    """
    target = view_path() if path is None else Path(path)
    existing = load_view(target)
    incoming = normalize_view(payload)
    merged = dict(existing["properties"])
    merged.update(incoming["properties"])
    return _write_view(target, merged)


def merge_defaults(defaults: dict[str, str], path: Path | None = None) -> dict[str, dict[str, str]]:
    """Add property keys that are not in the file yet.

    A saved shown or hidden choice is never replaced by a default. If nothing
    new is added, the file bytes are left untouched.
    """
    target = view_path() if path is None else Path(path)
    existing = load_view(target)
    merged = dict(existing["properties"])
    changed = False
    for name, visibility in defaults.items():
        if not isinstance(name, str) or not name.strip() or name in merged:
            continue
        if visibility not in VISIBILITY:
            continue
        merged[name] = visibility
        changed = True
    if not changed:
        return {"properties": merged}
    return _write_view(target, merged)


def _write_view(target: Path, properties: dict[str, str]) -> dict[str, dict[str, str]]:
    cleaned = {"properties": properties}
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(cleaned, indent=2) + "\n", encoding="utf-8")
    return cleaned
