"""Measurement values carried on a pytest JUnit test case.

Properties win over free text. Text is then scanned in this order: system-out,
system-err, the failure/error/skipped message, then the element body. The first
value for a field sticks; later sources fill only blanks.

Property names and key=value keys are case-insensitive. Spaces, hyphens, and
dots in a property name are treated as underscores (``lower-limit`` and
``lower limit`` match ``lower_limit``).

Measurement name (test type), first match:

- measurement
- measurement_name
- metric
- test_type
- test_name

Measured value:

- measured
- measured_value
- actual
- value
- result

Target:

- target
- nominal
- expected
- setpoint

Lower boundary:

- min
- minimum
- lower
- lower_limit
- lsl
- low

Upper boundary:

- max
- maximum
- upper
- upper_limit
- usl
- high

In system-out, system-err, and messages, numeric fields must appear as
``key=value`` with a dot decimal (``measured=3.31``). A unit suffix is ignored
(``3.31 V``). A measurement name in text must be a single token
(``measurement=voltage``). Names with spaces belong in a JUnit property.
"""

from __future__ import annotations

from dataclasses import replace
import re

from pytest_junit_viewer.parse import TestCase

NAME_KEYS = (
    "measurement",
    "measurement_name",
    "metric",
    "test_type",
    "test_name",
)
MEASURED_KEYS = (
    "measured",
    "measured_value",
    "actual",
    "value",
    "result",
)
TARGET_KEYS = ("target", "nominal", "expected", "setpoint")
MINIMUM_KEYS = ("min", "minimum", "lower", "lower_limit", "lsl", "low")
MAXIMUM_KEYS = ("max", "maximum", "upper", "upper_limit", "usl", "high")

_FIELDS = (
    ("name", NAME_KEYS),
    ("measured", MEASURED_KEYS),
    ("target", TARGET_KEYS),
    ("minimum", MINIMUM_KEYS),
    ("maximum", MAXIMUM_KEYS),
)
_KEY_TO_FIELD = {key: field for field, keys in _FIELDS for key in keys}

_NUMBER = r"[+-]?(?:\d+\.\d+|\d+|\.\d+)(?:[eE][+-]?\d+)?"
_KV = re.compile(
    rf"(?<![A-Za-z0-9_])([A-Za-z][A-Za-z0-9_.-]*)\s*=\s*({_NUMBER})"
)
_NAME_KV = re.compile(
    r"(?<![A-Za-z0-9_])(measurement|measurement_name|metric|test_type|test_name)"
    r"\s*=\s*([A-Za-z0-9_.+/-]+)",
    re.IGNORECASE,
)
_NUM_PREFIX = re.compile(rf"^\s*({_NUMBER})")


def normalize_key(key: str) -> str:
    text = key.strip().lower().replace("-", "_").replace(" ", "_").replace(".", "_")
    while "__" in text:
        text = text.replace("__", "_")
    return text


def parse_float(value: str) -> float | None:
    match = _NUM_PREFIX.match(value.strip())
    if match is None:
        return None
    try:
        return float(match.group(1))
    except ValueError:
        return None


def annotate(case: TestCase) -> TestCase:
    found: dict[str, object] = {}
    for name, value in case.properties:
        _set_field(found, normalize_key(name), value)
    for blob in (case.system_out, case.system_err, case.message, case.detail):
        _take_text(found, blob)
    return replace(
        case,
        measurement_name=_as_str(found.get("name")),
        measured=_as_float(found.get("measured")),
        target=_as_float(found.get("target")),
        minimum=_as_float(found.get("minimum")),
        maximum=_as_float(found.get("maximum")),
    )


def _set_field(found: dict[str, object], key: str, raw: str) -> None:
    field = _KEY_TO_FIELD.get(key)
    if field is None or field in found:
        return
    if field == "name":
        text = raw.strip()
        if text:
            found[field] = text
        return
    number = parse_float(raw)
    if number is None:
        return
    found[field] = number


def _take_text(found: dict[str, object], blob: str) -> None:
    if not blob:
        return
    if "name" not in found:
        for match in _NAME_KV.finditer(blob):
            _set_field(found, normalize_key(match.group(1)), match.group(2))
    for match in _KV.finditer(blob):
        _set_field(found, normalize_key(match.group(1)), match.group(2))


def _as_str(value: object) -> str | None:
    if isinstance(value, str) and value:
        return value
    return None


def _as_float(value: object) -> float | None:
    if isinstance(value, float):
        return value
    return None
