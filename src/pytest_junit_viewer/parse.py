"""Parse pytest JUnit XML (``pytest --junitxml``)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import xml.etree.ElementTree as ET


class JUnitParseError(Exception):
    """The file is missing or is not pytest JUnit XML."""


@dataclass
class TestCase:
    name: str
    classname: str
    time: float
    status: str
    message: str
    detail: str
    system_out: str
    system_err: str
    properties: list[tuple[str, str]]
    file: str
    line: str
    source: str
    measurement_name: str | None = None
    measured: float | None = None
    target: float | None = None
    minimum: float | None = None
    maximum: float | None = None


@dataclass
class Report:
    source: str
    tests: list[TestCase] = field(default_factory=list)
    timestamp: str = ""
    suite_seconds: float | None = None

    @property
    def passed(self) -> int:
        return _count(self.tests, "passed")

    @property
    def failed(self) -> int:
        return _count(self.tests, "failed")

    @property
    def errors(self) -> int:
        return _count(self.tests, "error")

    @property
    def skipped(self) -> int:
        return _count(self.tests, "skipped")

    @property
    def total(self) -> int:
        return len(self.tests)

    @property
    def duration(self) -> float:
        if self.suite_seconds is not None:
            return self.suite_seconds
        return sum(test.time for test in self.tests)


def _count(tests: list[TestCase], status: str) -> int:
    return sum(1 for test in tests if test.status == status)


def parse_path(path: Path) -> Report:
    source = str(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise JUnitParseError(f"Cannot read {path}: {exc}") from exc
    return parse_xml(text, source=source)


def parse_xml(text: str, source: str = "") -> Report:
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise JUnitParseError(f"Invalid XML in {source or 'input'}: {exc}") from exc
    from pytest_junit_viewer.measurements import annotate

    tests: list[TestCase] = []
    timestamps: list[str] = []
    suite_seconds = 0.0
    saw_time = False
    for suite in _iter_suites(root):
        stamp = suite.attrib.get("timestamp", "").strip()
        if stamp:
            timestamps.append(stamp)
        if "time" in suite.attrib:
            suite_seconds += _float_attr(suite.attrib.get("time"))
            saw_time = True
        for node in list(suite):
            if _local(node.tag) != "testcase":
                continue
            tests.append(annotate(_testcase(node, source)))
    return Report(
        source=source,
        tests=tests,
        timestamp=min(timestamps) if timestamps else "",
        suite_seconds=suite_seconds if saw_time else None,
    )


def _iter_suites(root: ET.Element):
    tag = _local(root.tag)
    if tag == "testsuite":
        yield root
        return
    if tag == "testsuites":
        suites = [child for child in list(root) if _local(child.tag) == "testsuite"]
        if suites:
            yield from suites
            return
        yield root
        return
    raise JUnitParseError(f"Unsupported JUnit root <{tag}>")


def _testcase(node: ET.Element, source: str) -> TestCase:
    failures: list[ET.Element] = []
    errors: list[ET.Element] = []
    skipped: list[ET.Element] = []
    outs: list[str] = []
    errs: list[str] = []
    properties: list[tuple[str, str]] = []
    for child in list(node):
        tag = _local(child.tag)
        if tag == "failure":
            failures.append(child)
        elif tag == "error":
            errors.append(child)
        elif tag == "skipped":
            skipped.append(child)
        elif tag == "system-out":
            outs.append(_text(child))
        elif tag == "system-err":
            errs.append(_text(child))
        elif tag == "properties":
            properties.extend(_properties(child))
    if errors:
        status = "error"
        chosen = errors
    elif failures:
        status = "failed"
        chosen = failures
    elif skipped:
        status = "skipped"
        chosen = skipped
    else:
        status = "passed"
        chosen = []
    messages = [item.attrib.get("message", "").strip() for item in chosen]
    messages = [item for item in messages if item]
    details = [_text(item) for item in chosen]
    details = [item for item in details if item]
    return TestCase(
        name=node.attrib.get("name", ""),
        classname=node.attrib.get("classname", ""),
        time=_float_attr(node.attrib.get("time")),
        status=status,
        message="\n".join(messages),
        detail="\n".join(details),
        system_out="\n".join(item for item in outs if item),
        system_err="\n".join(item for item in errs if item),
        properties=properties,
        file=node.attrib.get("file", ""),
        line=node.attrib.get("line", ""),
        source=source,
    )


def _properties(node: ET.Element) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    for child in list(node):
        if _local(child.tag) != "property":
            continue
        name = child.attrib.get("name", "")
        if "value" in child.attrib:
            value = child.attrib.get("value", "")
        else:
            value = _text(child)
        found.append((name, value))
    return found


def _text(node: ET.Element) -> str:
    return "".join(node.itertext()).strip()


def _local(tag: str) -> str:
    if tag.startswith("{"):
        return tag.split("}", 1)[1]
    return tag


def _float_attr(value: str | None) -> float:
    if value is None or value == "":
        return 0.0
    try:
        return float(value)
    except ValueError:
        return 0.0
