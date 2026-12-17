from pathlib import Path
import json
from urllib.request import Request, urlopen

from pytest_junit_viewer.charts import ChartPoint, svg_chart
from pytest_junit_viewer.cli import main
from pytest_junit_viewer.discover import discover, group_files
from pytest_junit_viewer.html_report import render_report
from pytest_junit_viewer.parse import parse_path, parse_xml
from pytest_junit_viewer.server import render_viewer, start_server

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "samples" / "junit.xml"
EVIDENCE = ROOT / "samples" / "evidence"


def test_sample_report_counts_and_does_not_let_stdout_override_properties():
    report = parse_path(SAMPLE)
    assert report.passed == 2
    assert report.failed == 1
    assert report.errors == 1
    assert report.skipped == 1
    assert report.total == 5
    assert report.duration == 0.123
    voltage = next(test for test in report.tests if test.name == "test_voltage")
    assert voltage.measurement_name == "voltage"
    assert voltage.measured == 3.31
    assert voltage.target == 3.30
    assert voltage.minimum == 3.20
    assert voltage.maximum == 3.40
    assert voltage.file == "tests/test_power.py"
    assert voltage.line == "12"
    failed = next(test for test in report.tests if test.name == "test_fails")
    assert failed.status == "failed"
    assert "<script>alert(1)</script>" in failed.detail
    assert "stdout from the sensor" in report.tests[0].system_out
    assert "stderr from the sensor" in report.tests[0].system_err


def test_single_testsuite_root_and_text_measurements():
    xml = """<?xml version="1.0" encoding="utf-8"?>
    <testsuite name="pytest" time="0.5" timestamp="2026-02-02T00:00:00">
      <testcase classname="bench.power" name="test_current" time="0.5">
        <system-out>measurement=current measured=0.47 target=0.50 min=0.45 max=0.55</system-out>
      </testcase>
    </testsuite>
    """
    report = parse_xml(xml, source="memory")
    test = report.tests[0]
    assert test.status == "passed"
    assert test.measurement_name == "current"
    assert test.measured == 0.47
    assert test.target == 0.50
    assert test.minimum == 0.45
    assert test.maximum == 0.55
    assert report.duration == 0.5


def test_failure_message_supplies_measured_value():
    xml = """<testsuite time="0.1">
      <testcase classname="bench.power" name="test_voltage">
        <properties>
          <property name="measurement" value="voltage"/>
          <property name="max" value="3.40"/>
        </properties>
        <failure message="measured=3.48 exceeds max=3.40">too high</failure>
      </testcase>
    </testsuite>
    """
    test = parse_xml(xml).tests[0]
    assert test.status == "failed"
    assert test.measured == 3.48
    assert test.maximum == 3.40
    assert test.measurement_name == "voltage"


def test_html_report_is_dark_self_contained_and_escapes_text():
    html = render_report(parse_path(SAMPLE))
    assert "<body>" in html
    assert 'class="light"' not in html
    assert "#141820" in html
    assert "Light theme" in html
    assert "stdout from the sensor" in html
    assert "stderr from the sensor" in html
    assert "Passed" in html and "Failed" in html and "Errors" in html and "Skipped" in html
    assert "0.123 s" in html
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "https://" not in html
    assert "http://" not in html
    assert "<svg" in html
    assert 'rel="stylesheet"' not in html
    assert "Measured" in html
    assert "3.31" in html


def test_chart_shows_limit_breach_on_dark_friendly_markup():
    svg = svg_chart(
        [
            ChartPoint("2026-01-10", 3.30, 3.30, 3.20, 3.40),
            ChartPoint("2026-01-11", 3.36, 3.30, 3.20, 3.40),
            ChartPoint("2026-01-12", 3.48, 3.30, 3.20, 3.40),
        ],
        title="voltage",
    )
    assert 'class="point outside"' in svg
    assert "3.48" in svg
    assert 'class="band"' in svg
    assert 'class="target"' in svg
    assert 'class="series"' in svg
    assert "https://" not in svg
    hostile = svg_chart([ChartPoint("</svg><script>", 1.0, 1.0, 0.0, 2.0)])
    assert "<script>" not in hostile
    assert "&lt;script&gt;" in hostile


def test_evidence_discovery_uses_documented_names_only():
    runs = discover(EVIDENCE)
    labels = [run.label for run in runs]
    assert labels == ["2026-01-10", "2026-01-11", "2026-01-12"]
    assert all(not any(name.endswith("notes.xml") for name in run.files) for run in runs)
    assert all("ignored.root" not in test.classname for run in runs for test in run.tests)
    latest = runs[-1]
    voltage = next(test for test in latest.tests if test.name == "test_voltage")
    current = next(test for test in latest.tests if test.name == "test_current")
    setup = next(test for test in latest.tests if test.name == "test_setup")
    assert voltage.measured == 3.48
    assert voltage.status == "failed"
    assert current.measured == 0.47
    assert current.measurement_name == "current"
    assert setup.status == "error"
    january = next(run for run in runs if run.label == "2026-01-11")
    aliased = next(test for test in january.tests if test.name == "test_current")
    assert aliased.measurement_name == "current"
    assert aliased.measured == 0.54
    assert aliased.minimum == 0.45
    assert aliased.maximum == 0.55


def test_folder_picker_paths_drop_the_selected_folder_name():
    xml = Path(EVIDENCE / "2026-01-10" / "junit.xml").read_text(encoding="utf-8")
    other = Path(EVIDENCE / "2026-01-12" / "results.xml").read_text(encoding="utf-8")
    runs = group_files(
        [
            ("evidence\\2026-01-10\\junit.xml", xml),
            ("evidence/2026-01-12/results.xml", other),
        ]
    )
    assert [run.label for run in runs] == ["2026-01-10", "2026-01-12"]


def test_case_insensitive_filename(tmp_path: Path):
    run = tmp_path / "run-a"
    run.mkdir()
    (run / "JUnit.XML").write_text(
        """<testsuite time="1"><testcase classname="c" name="n" time="1"/></testsuite>""",
        encoding="utf-8",
    )
    (tmp_path / "junit.xml").write_text(
        """<testsuite><testcase classname="root" name="nope"/></testsuite>""",
        encoding="utf-8",
    )
    found = discover(tmp_path)
    assert len(found) == 1
    assert found[0].label == "run-a"
    assert found[0].tests[0].classname == "c"


def test_cli_writes_html_and_prints_the_path(tmp_path: Path, capsys):
    output = tmp_path / "report.html"
    code = main([str(SAMPLE), "-o", str(output)])
    captured = capsys.readouterr()
    assert code == 0
    assert captured.out.strip() == str(output.resolve())
    text = output.read_text(encoding="utf-8")
    assert "#141820" in text
    assert "<body>" in text


def test_cli_missing_file_and_directory(tmp_path: Path, capsys):
    assert main([str(tmp_path / "missing.xml")]) == 2
    assert main([str(EVIDENCE)]) == 2
    error = capsys.readouterr().err
    assert "serve" in error


def test_server_page_api_and_chart():
    httpd = start_server(EVIDENCE, "127.0.0.1", 0)
    from threading import Thread

    thread = Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    host, port = httpd.server_address[:2]
    base = f"http://{host}:{port}"
    try:
        with urlopen(base + "/") as response:
            html = response.read().decode("utf-8")
        assert response.status == 200
        assert "#141820" in html
        assert "webkitdirectory" in html
        assert "<body>" in html
        assert 'class="light"' not in html
        assert "Light theme" in html
        assert "https://" not in html
        start = html.index('<script type="application/json" id="model">') + len(
            '<script type="application/json" id="model">'
        )
        end = html.index("</script>", start)
        model = json.loads(html[start:end])
        assert [run["label"] for run in model["runs"]] == [
            "2026-01-10",
            "2026-01-11",
            "2026-01-12",
        ]
        with urlopen(base + "/api/evidence") as response:
            again = json.load(response)
        assert again["runs"][2]["tests"][0]["measured"] == 3.48
        body = json.dumps(
            {
                "title": "voltage",
                "points": [
                    {"label": "2026-01-10", "measured": 3.30, "target": 3.30, "minimum": 3.20, "maximum": 3.40},
                    {"label": "2026-01-12", "measured": 3.48, "target": 3.30, "minimum": 3.20, "maximum": 3.40},
                ],
            }
        ).encode("utf-8")
        request = Request(
            base + "/api/chart",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request) as response:
            chart = json.load(response)
        assert 'class="point outside"' in chart["svg"]
        posted = json.dumps(
            {
                "files": [
                    {
                        "path": "evidence/only-run/pytest.xml",
                        "text": "<testsuite time=\"0.2\"><testcase classname=\"bench.power\" name=\"test_voltage\"><system-out>measurement=voltage measured=3.33 target=3.30 min=3.20 max=3.40</system-out></testcase></testsuite>",
                    }
                ]
            }
        ).encode("utf-8")
        request = Request(
            base + "/api/evidence",
            data=posted,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request) as response:
            chosen = json.load(response)
        assert chosen["runs"][0]["label"] == "only-run"
        assert chosen["runs"][0]["tests"][0]["measured"] == 3.33
        page = render_viewer({"evidence_path": "x", "runs": []})
        assert "Choose evidence folder" in page
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=5)
