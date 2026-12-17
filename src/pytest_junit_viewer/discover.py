"""Find pytest JUnit XML files inside an evidence folder.

The evidence folder contains one subfolder per test run. A file that sits
directly in the evidence folder is ignored. Inside each run folder the search
is recursive and case-insensitive. These file names are reports:

- junit.xml
- pytest.xml
- results.xml

Any other XML name, including notes.xml, is ignored. When a run folder
contains more than one of these files, their test cases are combined.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import os
from pathlib import Path

from pytest_junit_viewer.parse import JUnitParseError, TestCase, parse_xml

JUNIT_FILENAMES = frozenset({"junit.xml", "pytest.xml", "results.xml"})


@dataclass
class LoadedRun:
    label: str
    files: list[str] = field(default_factory=list)
    tests: list[TestCase] = field(default_factory=list)
    timestamp: str = ""
    suite_seconds: float = 0.0
    errors: list[str] = field(default_factory=list)


def discover(root: Path) -> list[LoadedRun]:
    root = root.resolve()
    if not root.is_dir():
        raise NotADirectoryError(str(root))
    found: list[tuple[str, str]] = []
    for child in sorted(root.iterdir(), key=lambda item: item.name.lower()):
        if not child.is_dir() or child.name.startswith("."):
            continue
        for dirpath, dirnames, filenames in os.walk(child, followlinks=False):
            dirnames[:] = sorted(name for name in dirnames if not name.startswith("."))
            for filename in sorted(filenames):
                if filename.lower() not in JUNIT_FILENAMES:
                    continue
                full = Path(dirpath) / filename
                if full.is_symlink() or not _is_within(root, full):
                    continue
                relative = full.resolve().relative_to(root).as_posix()
                found.append((relative, full.read_text(encoding="utf-8")))
    return group_files(found)


def group_files(files: list[tuple[str, str]]) -> list[LoadedRun]:
    """Group ``(relative path, xml text)`` pairs into run folders.

    A browser folder picker includes the chosen folder name
    (``evidence/run-1/junit.xml``). That common first segment is removed when
    every file would still sit inside a run folder afterwards. The run label
    is the first remaining directory. A file with no run directory is ignored.
    """
    parts_list = [_parts(path) for path, _text in files]
    if parts_list and all(len(parts) >= 2 for parts in parts_list):
        head = parts_list[0][0]
        if all(parts[0] == head for parts in parts_list):
            stripped = [parts[1:] for parts in parts_list]
            if all(len(parts) >= 2 for parts in stripped):
                parts_list = stripped
    buckets: dict[str, list[tuple[str, str]]] = {}
    order: list[str] = []
    for parts, item in zip(parts_list, files):
        if len(parts) < 2:
            continue
        label = parts[0]
        if label not in buckets:
            buckets[label] = []
            order.append(label)
        buckets[label].append(item)
    return [_load_bucket(label, buckets[label]) for label in order]


def _load_bucket(label: str, items: list[tuple[str, str]]) -> LoadedRun:
    tests: list[TestCase] = []
    errors: list[str] = []
    files: list[str] = []
    timestamps: list[str] = []
    suite_seconds = 0.0
    saw_time = False
    for path, text in items:
        files.append(path)
        try:
            report = parse_xml(text, source=path)
        except JUnitParseError as exc:
            errors.append(f"{path}: {exc}")
            continue
        tests.extend(report.tests)
        if report.timestamp:
            timestamps.append(report.timestamp)
        if report.suite_seconds is not None:
            saw_time = True
            suite_seconds += report.suite_seconds
    if not saw_time:
        suite_seconds = sum(test.time for test in tests)
    return LoadedRun(
        label=label,
        files=files,
        tests=tests,
        timestamp=min(timestamps) if timestamps else "",
        suite_seconds=suite_seconds,
        errors=errors,
    )


def _parts(path: str) -> list[str]:
    return [part for part in path.replace("\\", "/").split("/") if part not in ("", ".")]


def _is_within(root: Path, candidate: Path) -> bool:
    try:
        candidate.resolve().relative_to(root.resolve())
    except ValueError:
        return False
    return True
