"""JSON and HTML fragments shared by the report and the local viewer."""

from __future__ import annotations

import html
import json

from pytest_junit_viewer.charts import ChartPoint, format_number
from pytest_junit_viewer.discover import LoadedRun
from pytest_junit_viewer.parse import TestCase

STATUS_LABELS = {
    "passed": "Passed",
    "failed": "Failed",
    "error": "Error",
    "skipped": "Skipped",
}


def escape(text: str) -> str:
    return html.escape(text, quote=True)


def format_duration(seconds: float) -> str:
    return f"{format_number(seconds)} s"


def summary_dict(tests: list[TestCase], duration: float) -> dict[str, object]:
    return {
        "passed": sum(1 for test in tests if test.status == "passed"),
        "failed": sum(1 for test in tests if test.status == "failed"),
        "errors": sum(1 for test in tests if test.status == "error"),
        "skipped": sum(1 for test in tests if test.status == "skipped"),
        "total": len(tests),
        "duration": format_duration(duration),
        "duration_seconds": duration,
    }


def test_dict(test: TestCase) -> dict[str, object]:
    return {
        "name": test.name,
        "classname": test.classname,
        "time": test.time,
        "status": test.status,
        "message": test.message,
        "detail": test.detail,
        "system_out": test.system_out,
        "system_err": test.system_err,
        "properties": [{"name": name, "value": value} for name, value in test.properties],
        "file": test.file,
        "line": test.line,
        "source": test.source,
        "measurement_name": test.measurement_name,
        "measured": test.measured,
        "target": test.target,
        "minimum": test.minimum,
        "maximum": test.maximum,
    }


def model_from_runs(evidence_path: str, runs: list[LoadedRun]) -> dict[str, object]:
    payload = []
    for run in runs:
        payload.append(
            {
                "label": run.label,
                "files": list(run.files),
                "timestamp": run.timestamp,
                "errors": list(run.errors),
                "summary": summary_dict(run.tests, run.suite_seconds),
                "tests": [test_dict(test) for test in run.tests],
            }
        )
    payload.sort(key=lambda item: (str(item["timestamp"] or "9999-99-99"), str(item["label"])))
    return {"evidence_path": evidence_path, "runs": payload}


def dumps(data: object) -> str:
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")


def chart_points(tests: list[TestCase], label_of) -> list[tuple[str, list[ChartPoint]]]:
    groups: dict[str, list[ChartPoint]] = {}
    order: list[str] = []
    for test in tests:
        if test.measured is None:
            continue
        key = test.measurement_name or " ".join(part for part in (test.classname, test.name) if part)
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(
            ChartPoint(
                label=label_of(test),
                measured=test.measured,
                target=test.target,
                minimum=test.minimum,
                maximum=test.maximum,
            )
        )
    return [(key, groups[key]) for key in order]


def outside(measured: float | None, minimum: float | None, maximum: float | None) -> bool:
    if measured is None:
        return False
    if minimum is not None and measured < minimum:
        return True
    if maximum is not None and measured > maximum:
        return True
    return False


def summary_cards(summary: dict[str, object]) -> str:
    items = (
        ("Passed", summary["passed"]),
        ("Failed", summary["failed"]),
        ("Errors", summary["errors"]),
        ("Skipped", summary["skipped"]),
        ("Total", summary["total"]),
        ("Duration", summary["duration"]),
    )
    parts = []
    for label, value in items:
        parts.append(
            "<div class=\"stat\">"
            f"<span>{escape(str(label))}</span>"
            f"<strong>{escape(str(value))}</strong>"
            "</div>"
        )
    return "".join(parts)


def filter_buttons() -> str:
    buttons = (
        ("all", "All", True),
        ("passed", "Passed", False),
        ("failed", "Failed", False),
        ("error", "Errors", False),
        ("skipped", "Skipped", False),
    )
    parts = []
    for status, label, active in buttons:
        css = "is-active" if active else ""
        parts.append(
            f'<button type="button" data-filter="{status}" class="{css}">{label}</button>'
        )
    return "".join(parts)


def test_article(test: TestCase) -> str:
    bits = [
        f'<article class="test" data-status="{escape(test.status)}">',
        "<h3>" + escape(test.name or "(unnamed)") + "</h3>",
        '<p class="meta">',
        escape(STATUS_LABELS.get(test.status, test.status)),
        " · ",
        escape(test.classname or "no classname"),
        " · ",
        escape(format_duration(test.time)),
    ]
    if test.file:
        location = test.file
        if test.line:
            location = f"{location}:{test.line}"
        bits.append(" · " + escape(location))
    bits.append("</p>")
    if any(value is not None for value in (test.measured, test.target, test.minimum, test.maximum)):
        bits.append('<p class="measure">')
        if test.measurement_name:
            bits.append("<span><b>Measurement</b> " + escape(test.measurement_name) + "</span>")
        if test.measured is not None:
            bits.append("<span><b>Measured</b> " + escape(format_number(test.measured)) + "</span>")
        if test.target is not None:
            bits.append("<span><b>Target</b> " + escape(format_number(test.target)) + "</span>")
        if test.minimum is not None:
            bits.append("<span><b>Min</b> " + escape(format_number(test.minimum)) + "</span>")
        if test.maximum is not None:
            bits.append("<span><b>Max</b> " + escape(format_number(test.maximum)) + "</span>")
        if outside(test.measured, test.minimum, test.maximum):
            bits.append('<span class="outside-text">Outside limits</span>')
        bits.append("</p>")
    if test.message:
        bits.append("<p><b>Message</b></p><pre>" + escape(test.message) + "</pre>")
    if test.detail:
        bits.append("<p><b>Details</b></p><pre>" + escape(test.detail) + "</pre>")
    if test.system_out:
        bits.append("<p><b>Captured output</b></p><pre>" + escape(test.system_out) + "</pre>")
    if test.system_err:
        bits.append("<p><b>Captured stderr</b></p><pre>" + escape(test.system_err) + "</pre>")
    if test.properties:
        rows = []
        for name, value in test.properties:
            rows.append("<li>" + escape(name) + " = " + escape(value) + "</li>")
        bits.append("<p><b>Properties</b></p><ul>" + "".join(rows) + "</ul>")
    bits.append("</article>")
    return "".join(bits)
