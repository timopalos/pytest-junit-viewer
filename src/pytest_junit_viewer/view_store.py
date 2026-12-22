"""View settings that survive a reinstall of this package.

The file stores, for each property name, whether the page shows or hides it,
the run ids marked as favourites, and the properties on the custom histogram.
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


def empty_view() -> dict[str, object]:
    return {"properties": {}, "favourites": [], "histogramProperties": [], "customHistograms": [[]]}


def normalize_names(payload: object) -> list[str]:
    """Keep unique names. Drop blanks and non-strings."""
    source = payload if isinstance(payload, list) else []
    names: list[str] = []
    seen: set[str] = set()
    for item in source:
        if not isinstance(item, str):
            continue
        name = item.strip()
        if not name or name in seen:
            continue
        seen.add(name)
        names.append(name)
    return names


def normalize_histograms(payload: object) -> list[list[str]]:
    """Load the saved custom histograms.

    A newer file stores ``customHistograms`` as a list of property lists.
    An older file with only ``histogramProperties`` becomes one histogram.
    """
    source = payload if isinstance(payload, dict) else {}
    raw = source.get("customHistograms")
    histograms: list[list[str]] = []
    if isinstance(raw, list) and raw:
        for item in raw:
            histograms.append(normalize_names(item))
    if not histograms:
        histograms = [normalize_names(source.get("histogramProperties"))]
    return histograms


def normalize_view(payload: object) -> dict[str, object]:
    """Keep shown/hidden flags, favourite run ids, and custom histogram properties."""
    properties: dict[str, str] = {}
    source = payload.get("properties") if isinstance(payload, dict) else None
    if not isinstance(source, dict):
        source = {}
    for name, visibility in source.items():
        if not isinstance(name, str) or not name.strip():
            continue
        if visibility in VISIBILITY:
            properties[name] = visibility
    favourites = normalize_names(payload.get("favourites") if isinstance(payload, dict) else None)
    histograms = normalize_histograms(payload)
    return {
        "properties": properties,
        "favourites": favourites,
        "histogramProperties": list(histograms[0]),
        "customHistograms": histograms,
    }


def load_view(path: Path | None = None) -> dict[str, object]:
    target = view_path() if path is None else Path(path)
    if not target.is_file():
        return empty_view()
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return empty_view()
    return normalize_view(payload)


def save_view(payload: object, path: Path | None = None) -> dict[str, object]:
    """Merge shown/hidden updates, favourite ids, and histogram properties.

    Property keys omitted from ``payload`` stay as they were. Favourite ids
    are replaced only when ``payload`` includes ``favourites``. Custom
    histogram properties are replaced only when ``payload`` includes
    ``histogramProperties``. Install, upgrade, and starting the viewer do
    not call this.
    """
    target = view_path() if path is None else Path(path)
    existing = load_view(target)
    incoming = normalize_view(payload)
    merged = dict(existing["properties"])
    merged.update(incoming["properties"])
    favourites = list(existing["favourites"])
    if isinstance(payload, dict) and "favourites" in payload:
        favourites = list(incoming["favourites"])
    histograms = [list(item) for item in existing["customHistograms"]]
    if isinstance(payload, dict) and "customHistograms" in payload:
        histograms = [list(item) for item in incoming["customHistograms"]]
    elif isinstance(payload, dict) and "histogramProperties" in payload:
        rest = histograms[1:] if len(histograms) > 1 else []
        histograms = [list(incoming["histogramProperties"])] + rest
    return _write_view(
        target,
        {
            "properties": merged,
            "favourites": favourites,
            "histogramProperties": list(histograms[0]) if histograms else [],
            "customHistograms": histograms or [[]],
        },
    )


def merge_defaults(defaults: dict[str, str], path: Path | None = None) -> dict[str, object]:
    """Add property keys that are not in the file yet.

    A saved shown or hidden choice is never replaced by a default. Favourite
    ids and custom histogram properties stay as they were. If nothing new is
    added, the file bytes are left untouched.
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
    kept = {
        "properties": merged,
        "favourites": list(existing["favourites"]),
        "histogramProperties": list(existing["histogramProperties"]),
        "customHistograms": [list(item) for item in existing["customHistograms"]],
    }
    if not changed:
        return kept
    return _write_view(target, kept)


def _write_view(target: Path, view: dict[str, object]) -> dict[str, object]:
    cleaned = {
        "properties": dict(view.get("properties") or {}),
        "favourites": list(view.get("favourites") or []),
        "histogramProperties": list(view.get("histogramProperties") or []),
        "customHistograms": [list(item) for item in (view.get("customHistograms") or [[]])],
    }
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(cleaned, indent=2) + "\n", encoding="utf-8")
    return cleaned
