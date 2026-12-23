from pathlib import Path
import json
import subprocess

from pytest_junit_viewer.charts import ChartPoint, svg_chart
from pytest_junit_viewer.cli import main
from pytest_junit_viewer.discover import discover, group_files
from pytest_junit_viewer.parse import parse_path, parse_xml
from pytest_junit_viewer.viewer_page import render_page

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "samples" / "junit.xml"
EVIDENCE = ROOT / "samples" / "evidence"
VIEWER_JS = ROOT / "src" / "pytest_junit_viewer" / "viewer.js"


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


def test_default_test_list_is_run_01_and_number_queries_combine_with_status():
    assert _run_page_script("testNumber", {"name": "bench.power::voltage_run-01"}) == 1
    assert _run_page_script("testNumber", {"name": "run-01"}) == 1
    assert _run_page_script("testNumber", {"name": "sensor_run-10"}) == 10
    assert _run_page_script("parseTestSelection", {"text": ""}) is None
    assert _run_page_script("parseTestSelection", {"text": "01"}) == [1]
    assert _run_page_script("parseTestSelection", {"text": "1"}) == [1]
    assert _run_page_script("parseTestSelection", {"text": "1, 3, 5"}) == [1, 3, 5]
    assert _run_page_script("parseTestSelection", {"text": "1-5"}) == [1, 2, 3, 4, 5]
    assert _run_page_script("parseTestSelection", {"text": "1, 3-5, 10"}) == [1, 3, 4, 5, 10]
    names = ["alpha_run-01", "beta_run-02", "gamma_run-03", "delta_run-05"]
    statuses = ["passed", "failed", "passed", "skipped"]
    visible = [
        name
        for name, status in zip(names, statuses)
        if _run_page_script(
            "testVisible",
            {"name": name, "status": status, "statusFilter": "all", "selection": "01"},
        )
    ]
    assert visible == ["alpha_run-01"]
    bracketed = [
        "test_reboot_sequence[pcbu63-s1-mgmt-run-01]",
        "test_reboot_sequence[pcbu63-s1-mgmt-run-02]",
        "test_reboot_sequence[pcbu63-s1-mgmt-run-04]",
    ]
    assert _run_page_script("testNumber", {"name": bracketed[0]}) == 1
    assert _run_page_script("testNumber", {"name": bracketed[1]}) == 2
    default_shown = [
        name
        for name in bracketed
        if _run_page_script(
            "testVisible",
            {"name": name, "status": "passed", "statusFilter": "all", "selection": "01"},
        )
    ]
    assert default_shown == [bracketed[0]]
    typed_one = [
        name
        for name in bracketed
        if _run_page_script(
            "testVisible",
            {"name": name, "status": "passed", "statusFilter": "all", "selection": "1"},
        )
    ]
    assert typed_one == [bracketed[0]]
    mixed = [
        name
        for name in bracketed
        if _run_page_script(
            "testVisible",
            {"name": name, "status": "passed", "statusFilter": "all", "selection": "1, 3-5, 10"},
        )
    ]
    assert mixed == [bracketed[0], bracketed[2]]
    padded_range = [
        name
        for name in bracketed
        if _run_page_script(
            "testVisible",
            {"name": name, "status": "passed", "statusFilter": "all", "selection": "01-05"},
        )
    ]
    assert padded_range == bracketed
    passed_range = [
        name
        for name, status in zip(names, statuses)
        if _run_page_script(
            "testVisible",
            {"name": name, "status": status, "statusFilter": "passed", "selection": "1-3"},
        )
    ]
    assert passed_range == ["alpha_run-01", "gamma_run-03"]
    everything = [
        name
        for name, status in zip(names, statuses)
        if _run_page_script(
            "testVisible",
            {"name": name, "status": status, "statusFilter": "failed", "selection": ""},
        )
    ]
    assert everything == ["beta_run-02"]
    empty = [
        name
        for name, status in zip(names, statuses)
        if _run_page_script(
            "testVisible",
            {"name": name, "status": status, "statusFilter": "all", "selection": ""},
        )
    ]
    assert empty == names
    html = render_page()
    assert 'id="test-numbers" type="text" value=""' in html
    assert 'id="show-all-tests"' in html
    assert "Showing all tests." in html


def test_upgrade_and_startup_keep_saved_view_choices(tmp_path: Path):
    import socket
    from urllib.request import urlopen

    from pytest_junit_viewer.helper import ensure_view_writer
    from pytest_junit_viewer.view_store import load_view, merge_defaults, save_view

    target = tmp_path / "view.json"
    original = (
        '{\n  "properties": {\n    "requirement": "shown",\n    "component": "hidden"\n  }\n}\n'
    )
    target.write_text(original, encoding="utf-8")
    before = target.read_bytes()
    probe = socket.socket()
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()
    process = ensure_view_writer(port=port, path=target)
    assert process is not None
    try:
        with urlopen(f"http://127.0.0.1:{port}/view") as response:
            loaded = json.load(response)
        assert loaded["properties"]["requirement"] == "shown"
        assert loaded["properties"]["component"] == "hidden"
        assert target.read_bytes() == before
    finally:
        process.terminate()
        process.wait(timeout=5)
    save_view({"properties": {"odf_seconds": "shown"}}, target)
    kept = load_view(target)
    assert kept["properties"]["requirement"] == "shown"
    assert kept["properties"]["component"] == "hidden"
    assert kept["properties"]["odf_seconds"] == "shown"
    merge_defaults({"requirement": "hidden", "gbup.hostname": "hidden"}, target)
    merged = load_view(target)
    assert merged["properties"]["requirement"] == "shown"
    assert merged["properties"]["gbup.hostname"] == "hidden"


def test_opening_the_page_starts_the_writer_and_saves_the_view(tmp_path: Path):
    import socket
    from urllib.request import Request, urlopen

    from pytest_junit_viewer.helper import ensure_view_writer

    html = render_page()
    assert "Run pytest-junit-viewer helper" not in html
    assert "view file was not saved" not in html
    probe = socket.socket()
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()
    view_file = tmp_path / "view.json"
    process = ensure_view_writer(port=port, path=view_file)
    assert process is not None
    try:
        body = json.dumps(
            {"properties": {"requirement": "hidden", "component": "shown"}, "values": {"requirement": "REQ-15"}}
        ).encode("utf-8")
        request = Request(
            f"http://127.0.0.1:{port}/view",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request) as response:
            saved = json.load(response)
        assert saved == {
            "properties": {"requirement": "hidden", "component": "shown"},
            "favourites": [],
            "histogramProperties": [],
            "customHistograms": [[]],
        }
        text = view_file.read_text(encoding="utf-8")
        assert "REQ-15" not in text
        assert "hidden" in text
    finally:
        process.terminate()
        process.wait(timeout=5)


def test_property_list_is_names_with_show_hide_and_starts_hidden():
    assert _run_page_script("propertyShown", {"view": {"properties": {}}, "name": "requirement"}) is False
    assert _run_page_script(
        "propertyShown",
        {"view": {"properties": {"requirement": "shown"}}, "name": "requirement"},
    ) is True
    assert _run_page_script(
        "propertyShown",
        {"view": {"properties": {"requirement": "hidden"}}, "name": "requirement"},
    ) is False
    model = _run_page_script("buildModel", {"files": _evidence_files()})
    names = _run_page_script(
        "propertyNames",
        {"runs": model["runs"], "kind": "classname", "value": "bench.power"},
    )
    assert "measured" in names
    assert "2026-01-10" not in names
    assert all(isinstance(name, str) for name in names)
    html = render_page()
    assert 'id="property-visibility"' in html
    assert 'id="property-changes"' in html
    assert "<h2>Properties</h2>" not in html


def test_card_property_button_matches_the_properties_list():
    assert _run_page_script("propertyToggleLabel", {"view": {"properties": {}}, "name": "requirement"}) == "Show"
    assert _run_page_script(
        "propertyToggleLabel",
        {"view": {"properties": {"requirement": "hidden"}}, "name": "requirement"},
    ) == "Show"
    assert _run_page_script(
        "propertyToggleLabel",
        {"view": {"properties": {"requirement": "shown"}}, "name": "requirement"},
    ) == "Hide"
    assert _run_page_script("propertyToggleNext", {"view": {"properties": {}}, "name": "requirement"}) == "shown"
    assert _run_page_script(
        "propertyToggleNext",
        {"view": {"properties": {"requirement": "shown"}}, "name": "requirement"},
    ) == "hidden"
    assert _run_page_script(
        "propertyToggleNext",
        {"view": {"properties": {"component": "shown"}}, "name": "requirement"},
    ) == "shown"


def test_one_card_can_show_properties_while_others_stay_hidden():
    props = [
        {"name": "requirement", "value": "REQ-15"},
        {"name": "component", "value": "billing"},
    ]
    hidden = {"properties": {}}
    assert _run_page_script(
        "visibleCardProperties",
        {"properties": props, "view": hidden, "reveal": False},
    ) == []
    shown = _run_page_script(
        "visibleCardProperties",
        {"properties": props, "view": hidden, "reveal": True},
    )
    assert shown == props
    other = _run_page_script(
        "visibleCardProperties",
        {"properties": props, "view": hidden, "reveal": False},
    )
    assert other == []
    html = render_page()
    assert "Show properties" in html
    assert "Hide properties" in html
    assert ".card-head" in html
    assert "justify-content: space-between" in html


def test_suite_properties_include_generic_gbup_names():
    xml = """<testsuites><testsuite name="pytest" time="1" timestamp="2026-03-01T00:00:00">
      <properties>
        <property name="gbup.hostname" value="lab-bench"/>
        <property name="gbup.board_product" value="Orin"/>
        <property name="gbup.serial_number" value="SN-100"/>
        <property name="site" value="amsterdam"/>
      </properties>
      <testcase classname="bench.power" name="test_voltage" time="1">
        <properties><property name="requirement" value="REQ-1"/></properties>
      </testcase>
    </testsuite></testsuites>"""
    parsed = _run_page_script("parseXml", {"text": xml})
    assert parsed["suiteProperties"] == [
        {"name": "gbup.hostname", "value": "lab-bench"},
        {"name": "gbup.board_product", "value": "Orin"},
        {"name": "gbup.serial_number", "value": "SN-100"},
        {"name": "site", "value": "amsterdam"},
    ]
    assert parsed["tests"][0]["properties"] == [{"name": "requirement", "value": "REQ-1"}]
    empty = _run_page_script(
        "parseXml",
        {"text": '<testsuite name="pytest" time="0.1"><testcase classname="c" name="t" time="0.1"/></testsuite>'},
    )
    assert empty["suiteProperties"] == []
    html = render_page()
    assert 'id="suite-properties"' in html


def test_run_popup_groups_newest_day_first_and_strips_timestamp():
    parsed = _run_page_script(
        "parseRunId",
        {"label": "chat.da54.fullcoldstart-20261218T132231-329d7b"},
    )
    assert parsed["name"] == "chat.da54.fullcoldstart"
    assert parsed["time"] == "13:22:31"
    assert parsed["date"] == "18.12.2026"
    assert _run_page_script("parseRunId", {"label": "not-a-run-id"}) is None
    groups = _run_page_script(
        "groupRuns",
        {
            "runs": [
                {"label": "chat.da54.fullcoldstart-20261218T090000-aaaaaa", "timestamp": ""},
                {"label": "chat.da54.fullcoldstart-20261218T132231-329d7b", "timestamp": ""},
                {"label": "other-20261217T080000-bbbbbb", "timestamp": ""},
                {"label": "plain-folder", "timestamp": ""},
            ]
        },
    )
    assert groups[0]["date"] == "18.12.2026"
    assert [row["text"] for row in groups[0]["rows"]] == [
        "13:22:31 chat.da54.fullcoldstart",
        "09:00:00 chat.da54.fullcoldstart",
    ]
    assert groups[1]["date"] == "17.12.2026"
    assert groups[1]["rows"][0]["text"] == "08:00:00 other"
    assert groups[2]["rows"][0]["text"] == "plain-folder"
    benched = _run_page_script(
        "groupRuns",
        {
            "runs": [
                {
                    "label": "chat.da54.fullcoldstart-20261218T132231-329d7b",
                    "timestamp": "",
                    "hostname": "bench",
                },
                {"label": "plain-folder", "timestamp": "", "hostname": ""},
                {
                    "label": "other-20261217T080000-bbbbbb",
                    "timestamp": "",
                    "hostname": "lab-2",
                    "suiteProperties": [{"name": "bench", "value": "rack-a"}],
                },
            ]
        },
    )
    assert benched[0]["rows"][0]["text"] == "13:22:31 chat.da54.fullcoldstart bench"
    assert benched[1]["rows"][0]["text"] == "08:00:00 other rack-a"
    assert benched[2]["rows"][0]["text"] == "plain-folder"
    counted = _run_page_script(
        "groupRuns",
        {
            "runs": [
                {
                    "label": "plain-folder",
                    "timestamp": "",
                    "hostname": "bench",
                    "summary": {"passed": 1, "failed": 1, "errors": 1, "skipped": 0},
                },
                {
                    "label": "all-passed",
                    "timestamp": "",
                    "summary": {"passed": 2, "failed": 0, "errors": 0, "skipped": 0},
                },
                {
                    "label": "none-passed",
                    "timestamp": "",
                    "summary": {"passed": 0, "failed": 0, "errors": 0, "skipped": 1},
                },
            ]
        },
    )
    by_id = {row["id"]: row for group in counted for row in group["rows"]}
    assert by_id["plain-folder"]["text"] == "plain-folder bench"
    assert by_id["plain-folder"]["passed"] == 1
    assert by_id["plain-folder"]["other"] == 2
    assert by_id["all-passed"]["passed"] == 2
    assert by_id["all-passed"]["other"] == 0
    assert by_id["none-passed"]["passed"] == 0
    assert by_id["none-passed"]["other"] == 1
    assert _run_page_script(
        "runOutcomeCounts",
        {"run": {"summary": {"passed": 4, "failed": 1, "errors": 0, "skipped": 2}}},
    ) == {"passed": 4, "other": 3}
    sample = _run_page_script("parseXml", {"text": (EVIDENCE / "2026-01-10" / "junit.xml").read_text(encoding="utf-8")})
    assert sample["hostname"] == "bench"
    assert _run_page_script("benchValue", {"run": {"hostname": "bench", "suiteProperties": [], "tests": []}}) == "bench"
    assert _run_page_script(
        "benchValue",
        {"run": {"hostname": "bench", "suiteProperties": [{"name": "bench", "value": "rack-a"}], "tests": []}},
    ) == "rack-a"
    html = render_page()
    assert ".run-row.is-selected { border-color: var(--measured); font-weight: 700; }" in html
    assert 'button.className = "run-row is-selected"' in html
    top = groups[0]["rows"][0]["index"]
    opened = groups[1]["rows"][0]["index"]
    assert top != opened
    assert _run_page_script("runRowSelected", {"rowIndex": opened, "openedIndex": opened}) is True
    assert _run_page_script("runRowSelected", {"rowIndex": top, "openedIndex": opened}) is False
    assert "function markSelectedRun()" in html
    assert "markSelectedRun();" in html
    assert 'id="run-trigger"' in html
    assert 'id="run-popup"' in html
    assert "run-passed" in html
    assert "run-other" in html
    assert ".run-passed { color: var(--passed); }" in html
    assert ".run-other { color: var(--failed); }" in html
    assert 'button.setAttribute("data-run-label", row.text)' in html
    assert 'id="run-close"' in html
    assert 'id="run-backdrop"' in html
    assert "<select id=\"run\">" not in html


def test_test_cards_show_start_and_end_from_the_suite_timestamp():
    schedule = _run_page_script(
        "testSchedule",
        {
            "timestamp": "2026-01-12T08:00:00",
            "tests": [{"time": 0.012}, {"time": 0.008}, {"time": 0.001}],
        },
    )
    assert schedule == [
        {"start": "2026-01-12 08:00:00.000", "end": "2026-01-12 08:00:00.012"},
        {"start": "2026-01-12 08:00:00.012", "end": "2026-01-12 08:00:00.020"},
        {"start": "2026-01-12 08:00:00.020", "end": "2026-01-12 08:00:00.021"},
    ]
    whole = _run_page_script(
        "testSchedule",
        {"timestamp": "2026-01-12T08:00:00", "tests": [{"time": 1}, {"time": 2}]},
    )
    assert whole == [
        {"start": "2026-01-12 08:00:00", "end": "2026-01-12 08:00:01"},
        {"start": "2026-01-12 08:00:01", "end": "2026-01-12 08:00:03"},
    ]
    assert _run_page_script("testSchedule", {"timestamp": "", "tests": [{"time": 0.012}]}) == []
    html = render_page()
    assert "test-times" in html
    assert "testSchedule(run.timestamp, tests)" in html


def test_syslog_command_uses_card_times_and_orders_the_range():
    assert _run_page_script("syslogStamp", {"stamp": "2026-01-12 08:00:00.012"}) == "Jan 12 08:00:00"
    assert _run_page_script("syslogStamp", {"stamp": "2026-12-01 18:36:40"}) == "Dec 01 18:36:40"
    assert _run_page_script("syslogStamp", {"stamp": "2026-12-21 18:36:40.5"}) == "Dec 21 18:36:40"
    command = _run_page_script(
        "syslogCommand",
        {"start": "Dec 21 18:36:40", "end": "Dec 21 18:39:30"},
    )
    assert command == (
        'awk -v start_time="Dec 21 18:36:40" -v end_time="Dec 21 18:39:30" '
        '\'{t=sprintf("%s %02d %s",$1,$2,$3); if(t>start_time && t<=end_time) print}\' /var/log/syslog'
    )
    ordered = _run_page_script(
        "orderSyslogRange",
        {"first": "Dec 21 18:39:30", "second": "Dec 21 18:36:40"},
    )
    assert ordered == {"start": "Dec 21 18:36:40", "end": "Dec 21 18:39:30"}
    html = render_page()
    assert "copy-syslog" in html
    assert "execCommand(\"copy\")" in html
    assert 'copy.className = "copy-syslog"' in html
    assert html.index('copy.className = "copy-syslog"') < html.index('toggle.className = "show-card-properties"')
    assert "head.appendChild(copy);" in html
    assert html.index("head.appendChild(copy);") < html.index("head.appendChild(toggle);")


def test_helper_returns_the_evidence_path_and_opens_only_a_run_folder(tmp_path: Path):
    from pytest_junit_viewer.helper import evidence_payload, open_run_folder

    payload = evidence_payload(EVIDENCE)
    assert payload["path"] == str(EVIDENCE.resolve())
    assert payload["label"] == "evidence"
    assert any(item["path"].endswith("junit.xml") for item in payload["files"])
    opened = []
    target = open_run_folder(EVIDENCE, "2026-01-12", opener=opened.append)
    assert target == (EVIDENCE / "2026-01-12").resolve()
    assert opened == [target]
    try:
        open_run_folder(EVIDENCE, "../outside", opener=opened.append)
    except ValueError:
        pass
    else:
        raise AssertionError("escaped run folder was opened")
    html = render_page()
    assert "run-folder" in html
    assert "openRunXml" in html
    assert 'id="run-evidence-path"' not in html


def test_open_folder_reports_a_missing_path_and_a_bad_run(tmp_path: Path):
    from threading import Thread
    from urllib.error import HTTPError
    from urllib.request import Request, urlopen

    from pytest_junit_viewer.helper import start_helper

    httpd = start_helper("127.0.0.1", 0, tmp_path / "view.json")
    thread = Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    host, port = httpd.server_address[:2]
    try:
        missing = Request(
            f"http://{host}:{port}/open-folder",
            data=json.dumps({"run": "2026-01-12"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            urlopen(missing)
        except HTTPError as exc:
            assert exc.code == 409
        else:
            raise AssertionError("open without a chosen folder succeeded")
        bad = Request(
            f"http://{host}:{port}/open-folder",
            data=json.dumps({"run": "no-such-run", "path": str(EVIDENCE)}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            urlopen(bad)
        except HTTPError as exc:
            assert exc.code == 400
        else:
            raise AssertionError("open of a missing run folder succeeded")
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=5)
    html = render_page()
    opener = html.split("function openRunXml", 1)[1].split("on(byId(\"folder\")", 1)[0]
    assert "rebuildRunXml" in opener
    assert "window.open" in opener
    assert "locate-folder" not in opener
    assert "open-folder" not in opener
    assert 'id="run-folder-note"' in html
    assert html.index('id="run-folder-note"') > html.index('id="run-popup"')


def test_confirm_folder_accepts_the_picked_evidence_folder(tmp_path: Path):
    from pytest_junit_viewer.helper import evidence_matches

    files = []
    for path in sorted(EVIDENCE.rglob("*")):
        if path.is_file() and path.name.lower() in {"junit.xml", "pytest.xml", "results.xml"}:
            files.append(
                {
                    "path": "evidence/" + path.relative_to(EVIDENCE).as_posix(),
                    "size": path.stat().st_size,
                }
            )
    assert evidence_matches(EVIDENCE, "evidence", files) is True
    assert evidence_matches(tmp_path, "evidence", files) is False
    html = render_page()
    assert "confirmEvidencePath" in html
    assert "http://127.0.0.1:8766/confirm-folder" in html
    assert "chooseEvidenceFolder" not in html
    assert 'for="folder"' in html


def test_helper_locates_the_picked_evidence_folder():
    from pytest_junit_viewer.helper import locate_evidence_folder

    files = []
    for path in sorted(EVIDENCE.rglob("*")):
        if path.is_file() and path.name.lower() in {"junit.xml", "pytest.xml", "results.xml"}:
            files.append(
                {
                    "path": "evidence/" + path.relative_to(EVIDENCE).as_posix(),
                    "size": path.stat().st_size,
                }
            )
    found = locate_evidence_folder("evidence", files, roots=[ROOT])
    assert found == EVIDENCE.resolve()
    groups = _run_page_script(
        "groupRuns",
        {
            "runs": [
                {
                    "label": "chat.da54.fullcoldstart-20261218T132231-329d7b",
                    "timestamp": "",
                    "hostname": "bench",
                }
            ]
        },
    )
    assert groups[0]["rows"][0]["text"] == "13:22:31 chat.da54.fullcoldstart bench"
    assert groups[0]["rows"][0]["id"] == "chat.da54.fullcoldstart-20261218T132231-329d7b"
    html = render_page()
    assert "locateEvidencePath" in html
    assert "http://127.0.0.1:8766/locate-folder" in html
    assert "openRunXml" in html
    assert "openRunFolder" in html
    assert "chooseEvidenceFolder" not in html
    source = (ROOT / "src" / "pytest_junit_viewer" / "helper.py").read_text(encoding="utf-8")
    assert "CDEFGHIJKLMNOPQRSTUVWXYZ" not in source
    assert "os.walk(root" not in source


def test_locate_finishes_without_waiting_on_windows_shortcut_lookups(tmp_path: Path, monkeypatch):
    import time

    from pytest_junit_viewer import helper

    evidence = tmp_path / "evidence"
    run = evidence / "chat.da54.fullcoldstart-20261218T132231-329d7b"
    run.mkdir(parents=True)
    report = run / "results.xml"
    report.write_text("<testsuite name='run'></testsuite>", encoding="utf-8")
    files = [{"path": "evidence/" + run.name + "/results.xml", "size": report.stat().st_size}]

    calls = []

    def slow_powershell(command, capture_output=True, text=True, check=False, timeout=None):
        calls.append(command)
        time.sleep(0.05)
        raise helper.subprocess.TimeoutExpired(command, timeout or 2)

    fake_home = tmp_path / "home"
    recent_dir = fake_home / "AppData" / "Roaming" / "Microsoft" / "Windows" / "Recent"
    recent_dir.mkdir(parents=True)
    for index in range(40):
        (recent_dir / f"link{index}.lnk").write_text("shortcut", encoding="utf-8")

    monkeypatch.setattr(helper.sys, "platform", "win32")
    monkeypatch.setattr(helper.subprocess, "run", slow_powershell)
    monkeypatch.setattr(helper.Path, "home", classmethod(lambda cls: fake_home))
    monkeypatch.setattr(helper, "_likely_parents", lambda: [tmp_path])
    started = time.time()
    found = helper.locate_evidence_folder("evidence", files)
    elapsed = time.time() - started
    assert found == evidence.resolve()
    assert elapsed < 1
    assert calls == []


def test_choose_folder_falls_back_when_the_helper_cannot_supply_a_path():
    html = render_page()
    assert 'label[for="folder"]' in html
    assert 'for="folder"' in html
    assert "chooseEvidenceFolder" not in html
    assert "event.preventDefault();\n    chooseEvidenceFolder();" not in html
    assert 'id="folder" type="file" webkitdirectory' in html


def test_failed_error_and_skipped_cards_jump_to_the_matching_filter():
    assert _run_page_script("summaryCardFilter", {"label": "Failed"}) == "failed"
    assert _run_page_script("summaryCardFilter", {"label": "Errors"}) == "error"
    assert _run_page_script("summaryCardFilter", {"label": "Skipped"}) == "skipped"
    assert _run_page_script("summaryCardFilter", {"label": "Passed"}) == ""
    assert _run_page_script("summaryCardFilter", {"label": "Total"}) == ""
    assert _run_page_script("summaryCardFilter", {"label": "Duration"}) == ""
    html = render_page()
    assert 'id="tests-heading"' in html
    assert "jumpToTestsFilter" in html
    assert 'card.setAttribute("data-summary-filter", filter)' in html
    assert "button.stat" in html


def test_property_query_combines_with_status_and_test_numbers():
    name = "test_reboot_sequence[pcbu63-s1-mgmt-run-01]"
    props = [
        {"name": "odf_seconds", "value": "95.2"},
        {"name": "status", "value": "PASS"},
    ]
    query = "odf_seconds >= 95 AND status = PASS"
    visible = {
        "name": name,
        "status": "passed",
        "statusFilter": "passed",
        "selection": "01",
        "properties": props,
        "query": query,
    }
    assert _run_page_script("testVisible", visible) is True
    low = dict(visible)
    low["properties"] = [
        {"name": "odf_seconds", "value": "94.9"},
        {"name": "status", "value": "PASS"},
    ]
    assert _run_page_script("testVisible", low) is False
    other_status = dict(visible)
    other_status["statusFilter"] = "failed"
    assert _run_page_script("testVisible", other_status) is False
    other_number = dict(visible)
    other_number["selection"] = "02"
    assert _run_page_script("testVisible", other_number) is False
    string_miss = dict(visible)
    string_miss["query"] = "status = pass"
    assert _run_page_script("testVisible", string_miss) is False
    star = dict(visible)
    star["query"] = "status = P*"
    assert _run_page_script("testVisible", star) is True
    one = dict(visible)
    one["query"] = "status = P?SS"
    assert _run_page_script("testVisible", one) is True
    miss = dict(visible)
    miss["query"] = "status = F*"
    assert _run_page_script("testVisible", miss) is False
    still_numeric = dict(visible)
    still_numeric["query"] = "odf_seconds >= 95"
    assert _run_page_script("testVisible", still_numeric) is True
    numeric_miss = dict(visible)
    numeric_miss["query"] = "odf_seconds >= 100"
    assert _run_page_script("testVisible", numeric_miss) is False
    either = dict(visible)
    either["query"] = "status = PASS OR odf_seconds < 10 AND status = FAIL"
    assert _run_page_script("testVisible", either) is True
    invalid = dict(visible)
    invalid["query"] = "odf_seconds >="
    assert _run_page_script("testVisible", invalid) is True
    names = ["status", "odf_seconds", "gbup.hostname"]
    assert _run_page_script("propertySuggestions", {"names": names, "query": "od", "caret": 2}) == ["odf_seconds"]
    typed = "odf_seconds >= 95 AND sta"
    assert _run_page_script(
        "propertySuggestions",
        {"names": names, "query": typed, "caret": len(typed)},
    ) == ["status"]
    value_side = "odf_seconds >= 9"
    assert _run_page_script(
        "propertySuggestions",
        {"names": names, "query": value_side, "caret": len(value_side)},
    ) == []
    accepted = _run_page_script(
        "acceptPropertySuggestion",
        {"query": typed, "caret": len(typed), "name": "status"},
    )
    assert accepted["text"] == "odf_seconds >= 95 AND status "
    assert _run_page_script(
        "propertySuggestions",
        {"names": names, "query": accepted["text"], "caret": accepted["caret"]},
    ) == ["=", "!=", "<", "<=", ">", ">="]
    compared = _run_page_script(
        "acceptPropertySuggestion",
        {"query": accepted["text"], "caret": accepted["caret"], "name": ">="},
    )
    assert compared["text"] == "odf_seconds >= 95 AND status >= "
    assert _run_page_script(
        "propertySuggestions",
        {"names": names, "query": "odf_seconds >", "caret": len("odf_seconds >")},
    ) == [">", ">="]
    html = render_page()
    assert html.index('data-filter="skipped"') < html.index('id="test-numbers"')
    assert html.index('id="test-numbers"') < html.index('id="property-query"')
    counts = _run_page_script(
        "statusFilterCounts",
        {
            "tests": [
                {"name": "alpha_run-01", "status": "passed", "properties": [{"name": "odf_seconds", "value": "96"}]},
                {"name": "beta_run-02", "status": "failed", "properties": [{"name": "odf_seconds", "value": "90"}]},
                {"name": "gamma_run-01", "status": "passed", "properties": [{"name": "odf_seconds", "value": "97"}]},
                {"name": "delta_run-03", "status": "skipped", "properties": []},
            ],
            "selection": "",
            "query": "",
        },
    )
    assert counts == {"all": 4, "passed": 2, "failed": 1, "error": 0, "skipped": 1}
    numbered = _run_page_script(
        "statusFilterCounts",
        {
            "tests": [
                {"name": "alpha_run-01", "status": "passed", "properties": [{"name": "odf_seconds", "value": "96"}]},
                {"name": "beta_run-02", "status": "failed", "properties": [{"name": "odf_seconds", "value": "90"}]},
                {"name": "gamma_run-01", "status": "passed", "properties": [{"name": "odf_seconds", "value": "97"}]},
                {"name": "delta_run-03", "status": "skipped", "properties": []},
            ],
            "selection": "01",
            "query": "odf_seconds >= 95",
        },
    )
    assert numbered == {"all": 2, "passed": 2, "failed": 0, "error": 0, "skipped": 0}
    assert 'data-filter="all"' in html
    assert "paintStatusCounts" in html
    assert 'id="property-suggest"' in html
    assert 'id="property-query-note"' in html
    assert 'class="filter-row property-query-row"' in html
    assert ".property-query-row .suggest-wrap { display: block; width: 100%;" in html


def test_dynamic_histogram_shares_shown_properties_on_one_axis():
    svg = _run_page_script(
        "overlayHistogram",
        {
            "series": [
                {"name": "odf_seconds", "values": [1, 2], "color": "#79b8ff"},
                {"name": "reachable_seconds", "values": [10], "color": "#3ddc97"},
            ],
            "scale": "linear",
        },
    )
    assert 'data-lo="1"' in svg
    assert 'data-hi="10"' in svg
    assert "#79b8ff" in svg
    assert "#3ddc97" in svg
    assert svg.count('class="overlay-bar"') >= 2
    choices = _run_page_script(
        "overlayChoices",
        {
            "names": ["odf_seconds", "reachable_seconds", "status"],
            "view": {"properties": {"odf_seconds": "shown", "reachable_seconds": "hidden"}},
            "selected": [],
        },
    )
    assert choices == ["odf_seconds"]
    again = _run_page_script(
        "overlayChoices",
        {
            "names": ["odf_seconds", "reachable_seconds"],
            "view": {"properties": {"odf_seconds": "shown", "reachable_seconds": "shown"}},
            "selected": ["odf_seconds"],
        },
    )
    assert again == ["reachable_seconds"]
    html = render_page()
    assert html.index('id="dynamic-trend"') < html.index('id="trend"')
    assert html.index('id="tab-run"') < html.index('id="dynamic-run"')
    assert html.index('id="dynamic-run"') < html.index('id="run-charts"')
    assert 'id="dynamic-popup"' in html
    assert 'id="dynamic-close"' in html
    assert 'bindHistogramCard(block, block.querySelector(".chart"), scope + ":dynamic:" + histogramIndex)' in html
    add_handler = html.split("state.customHistograms[index].push(this.textContent);", 1)[1][:160]
    assert "closeDynamicPopup()" not in add_handler
    assert "render();" in add_handler
    assert "openDynamicPopup(index);" in add_handler
    assert "picks.appendChild(dynamicChip" not in html
    assert "dynamicChip" not in html
    assert "entry.appendChild(dynamicRemoveButton(selected[p], histogramIndex));" in html
    assert 'remove.className = "dynamic-remove"' in html
    assert ".dynamic-legend .dynamic-remove { margin-left: auto; }" in html
    assert ".histogram-card:not(.is-expanded) .dynamic-remove" not in html


def test_histogram_tabs_default_to_across_runs_and_switch():
    html = render_page()
    assert 'id="histogram-tabs"' in html
    assert html.index('id="histogram-tabs"') < html.index('id="tab-across"')
    assert html.index('id="tab-across"') < html.index('id="tab-run"')
    assert 'id="tab-across" class="is-active"' in html
    assert 'id="panel-across"' in html
    assert 'id="panel-run" role="tabpanel" aria-labelledby="tab-run" hidden' in html
    assert html.index('id="panel-across"') < html.index('id="dynamic-trend"')
    assert html.index('id="dynamic-trend"') < html.index('id="panel-run"')
    assert html.index('id="panel-run"') < html.index('id="dynamic-run"')
    assert html.index('id="property-visibility"') < html.index('id="tab-across"')
    assert 'id="y-scale"' not in html
    assert "<h2>Histograms across runs</h2>" not in html
    assert "<h2>This run</h2>" not in html
    default = _run_page_script("histogramTabView", {"selected": "across"})
    assert default == {"selected": "across", "acrossSelected": True, "runSelected": False}
    switched = _run_page_script("histogramTabView", {"selected": "run"})
    assert switched == {"selected": "run", "acrossSelected": False, "runSelected": True}
    assert 'state.histogramTab = "run"' in html
    assert "applyHistogramTab" in html


def test_histogram_cards_start_collapsed_and_ignore_graph_clicks():
    metrics = _run_page_script("histogramMetricsText", {"values": [1, 2, 3]})
    assert metrics.startswith("count 3")
    assert "min 1" in metrics
    assert "max 3" in metrics
    assert "stdev " in metrics
    assert "average 2" in metrics
    assert _run_page_script("histogramCardToggle", {"expanded": False, "insideGraph": False}) is True
    assert _run_page_script("histogramCardToggle", {"expanded": True, "insideGraph": False}) is False
    assert _run_page_script("histogramCardToggle", {"expanded": True, "insideGraph": True}) is True
    assert _run_page_script("histogramCardToggle", {"expanded": False, "insideGraph": True}) is False
    html = render_page()
    assert "chart.hidden = !expanded" in html
    assert "event.stopPropagation()" in html
    assert "histogram-card" in html
    assert ".chart[hidden] { display: none; }" in html


def test_histogram_quick_query_sets_range_and_unbounded_limits():
    start = {"property": "odf_seconds", "pending": None, "side": ""}
    first = _run_page_script(
        "quickQueryStep",
        {"session": start, "click": {"kind": "bar", "property": "odf_seconds", "value": 95}},
    )
    assert first["query"] == ""
    assert first["pending"] == 95
    ranged = _run_page_script(
        "quickQueryStep",
        {"session": first, "click": {"kind": "bar", "property": "odf_seconds", "value": 100}},
    )
    assert ranged["query"] == "odf_seconds >= 95 AND odf_seconds <= 100"
    upper = _run_page_script(
        "quickQueryStep",
        {"session": first, "click": {"kind": "right"}},
    )
    assert upper["query"] == "odf_seconds >= 95"
    left = _run_page_script("quickQueryStep", {"session": start, "click": {"kind": "left"}})
    lower = _run_page_script(
        "quickQueryStep",
        {"session": left, "click": {"kind": "bar", "property": "odf_seconds", "value": 95}},
    )
    assert lower["query"] == "odf_seconds <= 95"
    assert _run_page_script(
        "histogramCardToggle",
        {"expanded": True, "insideGraph": False, "quickQueryOn": True},
    ) is True
    preview = _run_page_script(
        "quickRangeMarks",
        {"session": first, "hoverValue": 100},
    )
    assert preview["low"] == 95
    assert preview["high"] == 100
    assert preview["lines"] == [95, 100]
    open_low = _run_page_script("quickRangeMarks", {"session": left, "hoverValue": 95})
    assert open_low["lowOpen"] is True
    assert open_low["high"] == 95
    assert _run_page_script(
        "quickQueryHoverValue",
        {"pointerX": 20, "padLeft": 64, "plotWidth": 700, "lo": 92.5, "hi": 172.578, "barValue": 92.5},
    ) == 92.5
    assert _run_page_script(
        "quickQueryHoverValue",
        {"pointerX": 780, "padLeft": 64, "plotWidth": 700, "lo": 92.5, "hi": 172.578, "barValue": 172.5},
    ) == 172.578
    edge = _run_page_script("quickRangeMarks", {"session": start, "hoverValue": 172.578})
    assert edge["lines"] == [172.578]
    html = render_page()
    assert "quick-query" in html
    assert "attachQuickQuery" in html
    assert 'state.quickQueryKey = ""' in html
    assert "state.propertyQuery = next.query" in html
    visible = {
        "name": "test_reboot_sequence[pcbu63-s1-mgmt-run-01]",
        "status": "passed",
        "statusFilter": "passed",
        "selection": "01",
        "properties": [{"name": "odf_seconds", "value": "96"}],
        "query": ranged["query"],
    }
    assert _run_page_script("testVisible", visible) is True
    visible["query"] = upper["query"]
    assert _run_page_script("testVisible", visible) is True
    visible["properties"] = [{"name": "odf_seconds", "value": "94"}]
    visible["query"] = lower["query"]
    assert _run_page_script("testVisible", visible) is True
    visible["query"] = ranged["query"]
    assert _run_page_script("testVisible", visible) is False


def test_long_property_values_crop_expand_and_show_line_feeds():
    assert _run_page_script("propertyDisplayText", {"value": "left&#10;right"}) == "left\nright"
    assert _run_page_script("propertyDisplayText", {"value": "left&#10right"}) == "left\nright"
    assert _run_page_script("propertyDisplayText", {"value": "left\nright"}) == "left\nright"
    short = "a" * 64
    assert _run_page_script("propertyDisplayCrop", {"value": short}) == {
        "full": short,
        "shown": short,
        "cropped": False,
    }
    long_value = "b" * 65
    cropped = _run_page_script("propertyDisplayCrop", {"value": long_value})
    assert cropped["cropped"] is True
    assert cropped["shown"] == ("b" * 61) + "..."
    assert cropped["full"] == long_value
    interpreted = ("c" * 60) + "&#10;" + ("d" * 10)
    after = _run_page_script("propertyDisplayCrop", {"value": interpreted})
    assert after["full"] == ("c" * 60) + "\n" + ("d" * 10)
    assert after["cropped"] is True
    assert after["shown"] == ("c" * 60) + "\n" + "..."
    opened = _run_page_script("propertyValueClick", {"expanded": False, "crop": cropped})
    assert opened == {"text": long_value, "expanded": True}
    closed = _run_page_script("propertyValueClick", {"expanded": True, "crop": cropped})
    assert closed == {"text": ("b" * 61) + "...", "expanded": False}
    html = render_page()
    assert "white-space: pre-wrap" in html
    assert "appendPropertyValue" in html


def test_shown_property_names_are_bold_in_the_visibility_popup():
    assert _run_page_script("propertyNameBold", {"view": {"properties": {"odf_seconds": "shown"}}, "name": "odf_seconds"}) is True
    assert _run_page_script("propertyNameBold", {"view": {"properties": {"status": "hidden"}}, "name": "status"}) is False
    assert _run_page_script("propertyNameBold", {"view": {"properties": {}}, "name": "status"}) is False
    html = render_page()
    assert "ul.property-toggles span.is-shown { font-weight: 700; }" in html
    assert 'label.className = "is-shown"' in html


def test_folder_prompt_and_property_visibility_popup():
    html = render_page()
    assert "This is the installed" not in html
    assert "Open this file" not in html
    assert "No evidence folder" not in html
    assert 'class="button needs-folder"' in html
    assert "#f5d76e" in html
    assert 'id="property-visibility"' in html
    assert "Properties visibility" in html
    assert 'id="property-popup"' in html
    assert 'id="property-close"' in html
    assert 'id="property-backdrop"' in html
    assert "needs-folder" in html.split("function loadModel")[1]


def test_summary_cards_share_one_wrapping_row():
    html = render_page()
    assert ".summary, .stats" in html
    assert "flex-wrap: wrap" in html
    assert "flex: 1 1 140px" in html
    assert "#summary > div { flex: 1 1 100%; }" not in html
    assert "#summary > div:not(.stat) { flex: 1 1 100%; }" in html


def test_page_is_dark_and_chooses_the_folder_itself():
    html = render_page()
    assert "<body>" in html
    assert 'class="light"' not in html
    assert "#141820" in html
    assert "Light theme" in html
    assert 'id="folder"' in html
    assert "webkitdirectory" in html
    assert 'id="type"' in html
    assert 'id="run"' in html
    assert "Choose evidence folder" in html
    assert "fetch(" not in html
    assert "/api/" not in html
    assert "XMLHttpRequest" in html
    assert "https://" not in html
    assert "http://127.0.0.1:8766/view" in html
    assert "suite property BUILD_ID" not in html
    assert 'rel="stylesheet"' not in html
    assert "<script src=" not in html


def test_cli_writes_the_page_without_a_folder(tmp_path: Path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert main([]) == 0
    captured = capsys.readouterr()
    output = tmp_path / "pytest-junit-viewer.html"
    assert captured.out.splitlines()[0] == str(output.resolve())
    text = output.read_text(encoding="utf-8")
    assert "webkitdirectory" in text
    assert "#141820" in text
    assert "<body>" in text


def test_cli_refuses_to_take_the_evidence_folder(capsys):
    assert main([str(EVIDENCE)]) == 2
    assert main([str(SAMPLE)]) == 2
    error = capsys.readouterr().err
    assert "HTML page" in error
    assert "Choose evidence folder" in error
    assert "serve" not in error


def test_test_type_in_several_runs_keeps_measured_target_and_limits():
    evidence = _evidence_files()
    model = _run_page_script("buildModel", {"files": evidence})
    voltage = _run_page_script(
        "collectTrend",
        {"runs": model["runs"], "kind": "measurement", "value": "voltage"},
    )
    assert [point["run"] for point in voltage] == ["2026-01-10", "2026-01-11", "2026-01-12"]
    assert [point["measured"] for point in voltage] == [3.3, 3.36, 3.48]
    assert [point["target"] for point in voltage] == [3.3, 3.3, 3.3]
    assert [point["minimum"] for point in voltage] == [3.2, 3.2, 3.2]
    assert [point["maximum"] for point in voltage] == [3.4, 3.4, 3.4]
    by_name = _run_page_script(
        "collectTrend",
        {"runs": model["runs"], "kind": "test", "value": "test_voltage"},
    )
    assert [point["measured"] for point in by_name] == [3.3, 3.36, 3.48]

    later_only = _run_page_script(
        "buildModel",
        {
            "files": [
                {
                    "path": "evidence/run-a/junit.xml",
                    "text": "<testsuite time='0.1' timestamp='2026-02-01T00:00:00'><testcase classname='bench.power' name='test_other' time='0.1'><properties><property name='measurement' value='other'/><property name='measured' value='1'/></properties></testcase></testsuite>",
                },
                {
                    "path": "evidence/run-b/junit.xml",
                    "text": "<testsuite time='0.1' timestamp='2026-02-02T00:00:00'><testcase classname='bench.power' name='test_voltage' time='0.1'><properties><property name='measurement' value='voltage'/><property name='measured' value='3.10'/><property name='target' value='3.30'/><property name='min' value='3.20'/><property name='max' value='3.40'/></properties></testcase></testsuite>",
                },
                {
                    "path": "evidence/run-c/results.xml",
                    "text": "<testsuite time='0.1' timestamp='2026-02-03T00:00:00'><testcase classname='bench.power' name='test_voltage' time='0.1'><properties><property name='measurement' value='voltage'/><property name='measured' value='3.50'/><property name='target' value='3.30'/><property name='min' value='3.20'/><property name='max' value='3.40'/></properties></testcase></testsuite>",
                },
            ]
        },
    )
    # The selected run in the page can be the earliest one. Voltage still has
    # to come back from the later run folders, not an empty series.
    points = _run_page_script(
        "collectTrend",
        {"runs": later_only["runs"], "kind": "measurement", "value": "Voltage"},
    )
    assert [point["run"] for point in points] == ["run-b", "run-c"]
    assert [point["measured"] for point in points] == [3.1, 3.5]
    assert points[0]["target"] == 3.3
    assert points[0]["minimum"] == 3.2
    assert points[1]["maximum"] == 3.4


def test_properties_are_listed_and_compared_across_runs():
    fixture = Path("/cursor/stores/self/docs/pytest-junit-examples/output-and-properties.xml")
    parsed = _run_page_script("parseXml", {"text": fixture.read_text(encoding="utf-8")})
    streams = next(test for test in parsed["tests"] if test["name"] == "test_captured_streams")
    failed = next(test for test in parsed["tests"] if test["name"] == "test_failure_with_stdout")
    assert streams["properties"] == [
        {"name": "requirement", "value": "REQ-15"},
        {"name": "component", "value": "billing"},
    ]
    assert {"name": "requirement", "value": "REQ-22 <tax>"} in failed["properties"]
    suite = {item["name"]: item["value"] for item in parsed["suiteProperties"]}
    assert suite["BUILD_ID"] == "88421"
    assert suite["BRANCH"] == "feature/quotes & <angles>"

    model = _run_page_script("buildModel", {"files": _evidence_files()})
    changes = _run_page_script(
        "collectPropertyChanges",
        {"runs": model["runs"], "kind": "test", "value": "test_voltage"},
    )
    assert changes["runs"] == ["2026-01-10", "2026-01-11", "2026-01-12"]
    measured = next(row for row in changes["rows"] if row["name"] == "measured" and row["scope"] == "testcase")
    target = next(row for row in changes["rows"] if row["name"] == "target" and row["scope"] == "testcase")
    assert measured["values"] == ["3.30", "3.36", ""]
    assert measured["changed"] is True
    assert target["values"] == ["3.30", "3.30", "3.30"]
    assert target["changed"] is False
    lower = next(row for row in changes["rows"] if row["name"] == "lower_limit")
    assert lower["values"][1] == "3.20"
    assert lower["changed"] is True
    trend = _run_page_script(
        "collectTrend",
        {"runs": model["runs"], "kind": "test", "value": "test_voltage"},
    )
    assert [point["run"] for point in trend] == changes["runs"]

    second = fixture.read_text(encoding="utf-8").replace("REQ-15", "REQ-15b").replace("88421", "88422")
    varied = _run_page_script(
        "buildModel",
        {
            "files": [
                {"path": "evidence/run-a/junit.xml", "text": fixture.read_text(encoding="utf-8")},
                {"path": "evidence/run-b/results.xml", "text": second},
            ]
        },
    )
    requirement = _run_page_script(
        "collectPropertyChanges",
        {"runs": varied["runs"], "kind": "test", "value": "test_captured_streams"},
    )
    row = next(item for item in requirement["rows"] if item["name"] == "requirement" and item["scope"] == "testcase")
    assert row["values"] == ["REQ-15", "REQ-15b"]
    assert row["changed"] is True
    build = next(item for item in requirement["rows"] if item["name"] == "BUILD_ID" and item["scope"] == "suite")
    assert build["values"] == ["88421", "88422"]
    assert build["changed"] is True
    assert requirement["runs"] == ["run-a", "run-b"]


def test_histograms_fit_the_x_axis_to_values_across_runs():
    model = _run_page_script("buildModel", {"files": _evidence_files()})
    series = _run_page_script(
        "numericSeries",
        {"runs": model["runs"], "kind": "classname", "value": "bench.power"},
    )
    measured = next(item for item in series if item["name"] == "measured")
    assert 3.48 in measured["values"]
    assert 0.47 in measured["values"]
    svg = _run_page_script("histogram", {"values": measured["values"], "title": "measured"})
    assert f'data-min="{_axis(min(measured["values"]))}"' in svg
    assert f'data-max="{_axis(max(measured["values"]))}"' in svg
    assert 'class="bar"' in svg
    voltage = _run_page_script("histogram", {"values": [3.3, 3.36, 3.48], "title": "voltage"})
    assert 'data-min="3.3"' in voltage
    assert 'data-max="3.48"' in voltage
    assert "0.47" not in voltage
    current = _run_page_script("histogram", {"values": [0.47, 0.5, 0.54], "title": "current"})
    assert 'data-min="0.47"' in current
    assert 'data-max="0.54"' in current
    assert "3.48" not in current


def test_histogram_reports_stats_log_scale_and_pointer_x():
    values = [92.5] * 80 + [92.6] * 20 + [172.578]
    stats = _run_page_script("histogramStats", {"values": values})
    assert stats["count"] == 101
    assert stats["min"] == 92.5
    assert stats["max"] == 172.578
    assert abs(stats["average"] - (sum(values) / len(values))) < 1e-9
    assert stats["stdev"] > 0
    svg = _run_page_script("histogram", {"values": values, "title": "odf_seconds", "scale": "log"})
    assert 'data-count="101"' in svg
    assert "count 101" in svg
    assert "min 92.5" in svg
    assert "max 172.578" in svg
    assert "stdev " in svg
    assert "average " in svg
    assert 'data-scale="log"' in svg
    assert 'class="chart-label hist-pointer"' in svg
    assert 'visibility="hidden"' in svg
    assert _run_page_script("barFraction", {"count": 0, "peak": 80, "logScale": True}) == 0
    one = _run_page_script("barFraction", {"count": 1, "peak": 80, "logScale": True})
    assert one > 0.05
    assert one < 1
    assert 'data-bin-count="' in svg
    assert 'data-whole="0"' in svg
    assert _run_page_script(
        "histogramBarValue",
        {"pointerX": 64, "padLeft": 64, "plotWidth": 700, "lo": 92.5, "bin": 0.1, "binCount": 801, "whole": False},
    ) == 92.5
    middle = _run_page_script(
        "histogramBarValue",
        {"pointerX": 64 + 700 * 0.5, "padLeft": 64, "plotWidth": 700, "lo": 92.5, "bin": 0.1, "binCount": 801, "whole": False},
    )
    assert middle == 132.5
    assert middle != (92.5 + 172.578) / 2
    assert _run_page_script(
        "histogramBarValue",
        {"pointerX": 764, "padLeft": 64, "plotWidth": 700, "lo": 92.5, "bin": 0.1, "binCount": 801, "whole": False},
    ) == 172.5
    assert _run_page_script(
        "histogramBarValue",
        {"pointerX": 200, "padLeft": 64, "plotWidth": 700, "lo": 1, "bin": 4.5, "binCount": 2, "whole": True},
    ) == 1
    html = render_page()
    assert 'id="y-scale"' not in html
    assert "addScaleButton" in html
    assert html.index("addQuickQueryButton(tools, chart, key, propertyName)") < html.index("addScaleButton(tools)")
    assert 'button.className = "y-scale"' in html


def test_histogram_zoom_uses_the_query_range_and_restores_the_full_range():
    full = _run_page_script("histogram", {"values": [1, 5, 10], "title": "odf_seconds", "scale": "linear"})
    assert 'data-lo="1"' in full
    assert 'data-hi="10"' in full
    zoomed = _run_page_script(
        "histogram",
        {"values": [1, 5, 10], "title": "odf_seconds", "scale": "linear", "range": {"lo": 5, "hi": 10}},
    )
    assert 'data-lo="5"' in zoomed
    assert 'data-hi="10"' in zoomed
    bounded = _run_page_script(
        "histogramZoomRange",
        {"marks": {"low": 5, "high": 8, "lowOpen": False, "highOpen": False}, "dataLo": 1, "dataHi": 10},
    )
    assert bounded == {"lo": 5, "hi": 8}
    open_low = _run_page_script(
        "histogramZoomRange",
        {"marks": {"low": None, "high": 8, "lowOpen": True, "highOpen": False}, "dataLo": 1, "dataHi": 10},
    )
    assert open_low == {"lo": 1, "hi": 8}
    open_high = _run_page_script(
        "histogramZoomRange",
        {"marks": {"low": 5, "high": None, "lowOpen": False, "highOpen": True}, "dataLo": 1, "dataHi": 10},
    )
    assert open_high == {"lo": 5, "hi": 10}
    assert _run_page_script("nextHistogramZoom", {"zoomed": False, "hasRange": False}) is False
    assert _run_page_script("nextHistogramZoom", {"zoomed": False, "hasRange": True}) is True
    assert _run_page_script("nextHistogramZoom", {"zoomed": True, "hasRange": True}) is False
    html = render_page()
    assert 'button.className = "zoom-tool"' in html
    assert 'setAttribute("aria-label", "Zoom")' in html
    assert 'setAttribute("title", "Zoom")' in html
    assert "height: 41.19px" in html
    assert "histogram-tools" in html
    assert ".histogram-card:not(.is-expanded) .histogram-tools" in html
    assert ".histogram-card:not(.is-expanded) .dynamic-add" not in html
    assert "button.tool-icon, label.button.tool-icon" in html
    assert html.count("height: 41.19px") >= 2
    assert 'state.logScale ? "LIN" : "LOG"' in html
    assert "<span>y-axis</span>" in html
    assert "width: 41.19px" in html
    assert 'state.logScale ? "Linear y-axis" : "Log y-axis"' in html
    assert "button.hidden = !state.quickMarks[key]" in html
    assert "tool-icon" in html


def test_decimal_histogram_bins_at_a_tenth_and_spaces_y_labels():
    values = [95.093, 95.093, 95.21, 95.34]
    svg = _run_page_script("histogram", {"values": values, "title": "reachable_seconds"})
    assert 'data-min="95.093"' in svg
    assert 'data-max="95.34"' in svg
    assert 'data-bin="0.1"' in svg
    assert svg.count('class="bar"') >= 3
    crowded = [95.093] * 40 + [95.4] * 15
    busy = _run_page_script("histogram", {"values": crowded, "title": "reachable_seconds"})
    step = int(busy.split('data-y-step="', 1)[1].split('"', 1)[0])
    assert step > 1
    texts = []
    for chunk in busy.split('class="chart-label y-tick"')[1:]:
        texts.append(int(chunk.split(">", 1)[1].split("<", 1)[0]))
    assert texts[0] == 0
    assert 1 < len(texts) < 40
    for index in range(1, len(texts)):
        assert texts[index] - texts[index - 1] >= step


def test_page_build_is_the_installed_package_not_a_junit_property():
    from pytest_junit_viewer import __version__
    from pytest_junit_viewer.build_info import installed_build

    info = installed_build()
    assert info["version"] == __version__
    assert str(info["label"]).startswith(__version__)
    assert "88421" not in str(info["label"])
    html = render_page()
    assert f"Build {info['label']}" in html
    assert "suite property BUILD_ID" not in html
    script = VIEWER_JS.read_text(encoding="utf-8")
    assert "function buildNumber" not in script
    assert "BUILD_ID" not in script


def test_view_file_stores_shown_or_hidden_not_property_values(tmp_path: Path):
    from threading import Thread
    from urllib.request import Request, urlopen

    from pytest_junit_viewer.helper import start_helper
    from pytest_junit_viewer.view_store import load_view, save_view, view_path

    home = tmp_path / "profile"
    target = view_path(home)
    package = Path(__file__).resolve().parents[1] / "src"
    assert target == home / ".pytest-junit-viewer" / "view.json"
    assert package not in target.parents
    saved = save_view(
        {
            "properties": {"requirement": "hidden", "component": "shown", "skip-me": "maybe"},
            "values": {"requirement": "REQ-15"},
        },
        target,
    )
    assert saved == {
        "properties": {"requirement": "hidden", "component": "shown"},
        "favourites": [],
        "histogramProperties": [],
        "customHistograms": [[]],
    }
    text = target.read_text(encoding="utf-8")
    assert "REQ-15" not in text
    assert "maybe" not in text
    assert load_view(target) == saved
    assert load_view(tmp_path / "missing.json") == {
        "properties": {},
        "favourites": [],
        "histogramProperties": [],
        "customHistograms": [[]],
    }

    httpd = start_helper("127.0.0.1", 0, target)
    thread = Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    host, port = httpd.server_address[:2]
    try:
        body = json.dumps(
            {"properties": {"BUILD_ID": "hidden", "requirement": "shown"}, "requirement": "REQ-22 <tax>"}
        ).encode("utf-8")
        request = Request(
            f"http://{host}:{port}/view",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request) as response:
            posted = json.load(response)
        assert posted["properties"]["BUILD_ID"] == "hidden"
        assert posted["properties"]["requirement"] == "shown"
        assert posted["properties"]["component"] == "shown"
        assert "REQ-22" not in target.read_text(encoding="utf-8")
        with urlopen(f"http://{host}:{port}/view") as response:
            assert json.load(response) == posted
        with urlopen(f"http://{host}:{port}/build") as response:
            built = json.load(response)
        from pytest_junit_viewer import __version__

        assert built["version"] == __version__
        assert built["label"].startswith(__version__)
        assert "88421" not in built["label"]
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=5)


def test_classname_list_follows_the_selected_run():
    model = _run_page_script("buildModel", {"files": _evidence_files()})
    early = _run_page_script("classnamesOnRun", {"run": model["runs"][0]})
    latest = _run_page_script("classnamesOnRun", {"run": model["runs"][2]})
    assert early == ["bench.power"]
    assert latest == ["bench.power", "bench.fixture"]
    cleaned = _run_page_script(
        "normalizeView",
        {"view": {"properties": {"requirement": "hidden", "measured": "shown"}, "values": {"requirement": "3.48"}}},
    )
    assert cleaned == {
        "properties": {"requirement": "hidden", "measured": "shown"},
        "favourites": [],
        "histogramProperties": [],
        "customHistograms": [[]],
    }


def test_favourite_stars_merge_into_the_saved_view(tmp_path: Path):
    from pytest_junit_viewer.view_store import load_view, save_view

    target = tmp_path / "view.json"
    save_view({"properties": {"requirement": "shown", "component": "hidden"}}, target)
    starred = save_view(
        {"favourites": ["chat.da54.fullcoldstart-20261218T132231-329d7b", "plain-folder"]},
        target,
    )
    assert starred["properties"]["requirement"] == "shown"
    assert starred["properties"]["component"] == "hidden"
    assert starred["favourites"] == [
        "chat.da54.fullcoldstart-20261218T132231-329d7b",
        "plain-folder",
    ]
    kept = save_view({"properties": {"odf_seconds": "shown"}}, target)
    assert kept["favourites"] == starred["favourites"]
    assert kept["properties"]["requirement"] == "shown"
    assert kept["properties"]["odf_seconds"] == "shown"
    cleared = save_view({"favourites": ["plain-folder"]}, target)
    assert cleared["favourites"] == ["plain-folder"]
    assert cleared["properties"]["requirement"] == "shown"
    assert cleared["properties"]["component"] == "hidden"
    assert load_view(target) == cleared
    cleaned = _run_page_script(
        "normalizeView",
        {
            "view": {
                "properties": {"requirement": "shown"},
                "favourites": ["plain-folder", "", "plain-folder", 3],
                "values": {"requirement": "3.48"},
            }
        },
    )
    assert cleaned == {
        "properties": {"requirement": "shown"},
        "favourites": ["plain-folder"],
        "histogramProperties": [],
        "customHistograms": [[]],
    }


def test_custom_histogram_properties_merge_into_the_saved_view(tmp_path: Path):
    from pytest_junit_viewer.view_store import load_view, save_view

    target = tmp_path / "view.json"
    save_view(
        {
            "properties": {"measured": "shown", "target": "shown"},
            "favourites": ["2026-01-12"],
        },
        target,
    )
    saved = save_view({"histogramProperties": ["measured", "target"]}, target)
    assert saved["properties"]["measured"] == "shown"
    assert saved["properties"]["target"] == "shown"
    assert saved["favourites"] == ["2026-01-12"]
    assert saved["histogramProperties"] == ["measured", "target"]
    kept = save_view({"properties": {"min": "hidden"}}, target)
    assert kept["histogramProperties"] == ["measured", "target"]
    assert kept["favourites"] == ["2026-01-12"]
    assert kept["properties"]["measured"] == "shown"
    removed = save_view({"histogramProperties": ["target"]}, target)
    assert removed["histogramProperties"] == ["target"]
    assert removed["favourites"] == ["2026-01-12"]
    assert removed["properties"]["min"] == "hidden"
    cleared = save_view({"histogramProperties": []}, target)
    assert cleared["histogramProperties"] == []
    assert cleared["properties"]["target"] == "shown"
    assert load_view(target) == cleared
    cleaned = _run_page_script(
        "normalizeView",
        {
            "view": {
                "properties": {"measured": "shown"},
                "favourites": ["2026-01-12"],
                "histogramProperties": ["measured", "", "measured", 3, "target"],
            }
        },
    )
    assert cleaned["histogramProperties"] == ["measured", "target"]
    html = render_page()
    assert "view.histogramProperties" in html
    assert "state.dynamicProperties = view.histogramProperties" in html
    groups = _run_page_script(
        "groupRuns",
        {"runs": [{"label": "plain-folder", "timestamp": ""}]},
    )
    assert groups[0]["rows"][0]["id"] == "plain-folder"
    html = render_page()
    assert "run-star" in html
    assert "toggleFavourite" in html
    assert "#run-trigger .run-favourite" in html
    assert "event.stopPropagation()" in html


def _axis(value: float) -> str:
    return f"{value:.4f}".rstrip("0").rstrip(".")


def _evidence_files():
    files = []
    for path in sorted(EVIDENCE.rglob("*")):
        if not path.is_file():
            continue
        files.append(
            {
                "path": "evidence/" + path.relative_to(EVIDENCE).as_posix(),
                "text": path.read_text(encoding="utf-8"),
            }
        )
    return files


def test_page_script_loads_an_evidence_folder_without_a_server():
    model = _run_page_script("buildModel", {"files": _evidence_files()})
    assert [run["label"] for run in model["runs"]] == [
        "2026-01-10",
        "2026-01-11",
        "2026-01-12",
    ]
    latest = model["runs"][2]
    voltage = next(test for test in latest["tests"] if test["name"] == "test_voltage")
    current = next(test for test in latest["tests"] if test["name"] == "test_current")
    assert voltage["measured"] == 3.48
    assert voltage["status"] == "failed"
    assert voltage["maximum"] == 3.4
    assert current["measured"] == 0.47
    assert current["measurement_name"] == "current"
    assert all("ignored.root" not in test["classname"] for run in model["runs"] for test in run["tests"])
    single = _run_page_script(
        "parseXml",
        {"text": SAMPLE.read_text(encoding="utf-8")},
    )
    sample_voltage = next(test for test in single["tests"] if test["name"] == "test_voltage")
    assert sample_voltage["measured"] == 3.31
    failed = next(test for test in single["tests"] if test["name"] == "test_fails")
    assert "<script>alert(1)</script>" in failed["detail"]
    svg = _run_page_script(
        "svgChart",
        {
            "points": [
                {"label": "2026-01-10", "measured": 3.30, "target": 3.30, "minimum": 3.20, "maximum": 3.40},
                {"label": "2026-01-12", "measured": 3.48, "target": 3.30, "minimum": 3.20, "maximum": 3.40},
            ],
            "title": "</svg><script>",
        },
    )
    assert 'class="point outside"' in svg
    assert "<script>" not in svg
    assert "3.48" in svg


def _run_page_script(operation: str, payload: dict):
    script = r"""
const fs = require("fs");
const vm = require("vm");
const context = { console };
vm.createContext(context);
vm.runInContext(fs.readFileSync(process.argv[1], "utf8"), context);
const payload = JSON.parse(fs.readFileSync(0, "utf8"));
let result;
if (process.argv[2] === "buildModel") result = context.JUnitViewer.buildModel(payload.files);
else if (process.argv[2] === "parseXml") result = context.JUnitViewer.parseXml(payload.text);
else if (process.argv[2] === "svgChart") result = context.JUnitViewer.svgChart(payload.points, payload.title);
else if (process.argv[2] === "histogram") result = context.JUnitViewer.histogram(payload.values, payload.title, payload.scale, payload.range);
else if (process.argv[2] === "histogramZoomRange") result = context.JUnitViewer.histogramZoomRange(payload.marks, payload.dataLo, payload.dataHi);
else if (process.argv[2] === "nextHistogramZoom") result = context.JUnitViewer.nextHistogramZoom(payload.zoomed, payload.hasRange);
else if (process.argv[2] === "overlayHistogram") result = context.JUnitViewer.overlayHistogram(payload.series, payload.scale);
else if (process.argv[2] === "bootOverlay") result = context.JUnitViewer.bootOverlay(payload.series);
else if (process.argv[2] === "customIpmiPlot") result = context.JUnitViewer.customIpmiPlot(payload.series, payload.name);
else if (process.argv[2] === "suiteCompareValues") result = context.JUnitViewer.suiteCompareValues(payload.runs, payload.name);
else if (process.argv[2] === "runsForCompare") result = context.JUnitViewer.runsForCompare(payload.runs, payload.name, payload.values);
else if (process.argv[2] === "runsForDateCompare") result = context.JUnitViewer.runsForDateCompare(payload.runs, payload.cutoff, payload.side);
else if (process.argv[2] === "histogramHeight") result = context.JUnitViewer.histogramHeight(payload.compareOn);
else if (process.argv[2] === "overlayChoices") result = context.JUnitViewer.overlayChoices(payload.names, payload.view, payload.selected);
else if (process.argv[2] === "histogramStats") result = context.JUnitViewer.histogramStats(payload.values);
else if (process.argv[2] === "barFraction") result = context.JUnitViewer.barFraction(payload.count, payload.peak, payload.logScale);
else if (process.argv[2] === "histogramPointerValue") result = context.JUnitViewer.histogramPointerValue(payload.pointerX, payload.padLeft, payload.plotWidth, payload.lo, payload.hi);
else if (process.argv[2] === "histogramBarValue") result = context.JUnitViewer.histogramBarValue(payload.pointerX, payload.padLeft, payload.plotWidth, payload.lo, payload.bin, payload.binCount, payload.whole);
else if (process.argv[2] === "numericSeries") result = context.JUnitViewer.numericSeries(payload.runs, payload.kind, payload.value);
else if (process.argv[2] === "collectTrend") result = context.JUnitViewer.collectTrend(payload.runs, payload.kind, payload.value);
else if (process.argv[2] === "collectPropertyChanges") result = context.JUnitViewer.collectPropertyChanges(payload.runs, payload.kind, payload.value);
else if (process.argv[2] === "classnamesOnRun") result = context.JUnitViewer.classnamesOnRun(payload.run);
else if (process.argv[2] === "normalizeView") result = context.JUnitViewer.normalizeView(payload.view);
else if (process.argv[2] === "propertyShown") result = context.JUnitViewer.propertyShown(payload.view, payload.name);
else if (process.argv[2] === "propertyNameBold") result = context.JUnitViewer.propertyNameBold(payload.view, payload.name);
else if (process.argv[2] === "propertyToggleLabel") result = context.JUnitViewer.propertyToggleLabel(payload.view, payload.name);
else if (process.argv[2] === "propertyToggleNext") result = context.JUnitViewer.propertyToggleNext(payload.view, payload.name);
else if (process.argv[2] === "propertyNames") result = context.JUnitViewer.propertyNames(payload.runs, payload.kind, payload.value);
else if (process.argv[2] === "visibleCardProperties") result = context.JUnitViewer.visibleCardProperties(payload.properties, payload.view, payload.reveal);
else if (process.argv[2] === "testNumber") result = context.JUnitViewer.testNumber(payload.name);
else if (process.argv[2] === "parseRunId") result = context.JUnitViewer.parseRunId(payload.label);
else if (process.argv[2] === "groupRuns") result = context.JUnitViewer.groupRuns(payload.runs);
else if (process.argv[2] === "runOutcomeCounts") result = context.JUnitViewer.runOutcomeCounts(payload.run);
else if (process.argv[2] === "benchValue") result = context.JUnitViewer.benchValue(payload.run);
else if (process.argv[2] === "parseTestSelection") result = context.JUnitViewer.parseTestSelection(payload.text);
else if (process.argv[2] === "testVisible") result = context.JUnitViewer.testVisible(payload.name, payload.status, payload.statusFilter, payload.selection, payload.properties, payload.query);
else if (process.argv[2] === "statusFilterCounts") result = context.JUnitViewer.statusFilterCounts(payload.tests, payload.selection, payload.query);
else if (process.argv[2] === "summaryCardFilter") result = context.JUnitViewer.summaryCardFilter(payload.label);
else if (process.argv[2] === "testSchedule") result = context.JUnitViewer.testSchedule(payload.timestamp, payload.tests);
else if (process.argv[2] === "syslogStamp") result = context.JUnitViewer.syslogStamp(payload.stamp);
else if (process.argv[2] === "syslogCommand") result = context.JUnitViewer.syslogCommand(payload.start, payload.end);
else if (process.argv[2] === "orderSyslogRange") result = context.JUnitViewer.orderSyslogRange(payload.first, payload.second);
else if (process.argv[2] === "propertySuggestions") result = context.JUnitViewer.propertySuggestions(payload.names, payload.query, payload.caret);
else if (process.argv[2] === "acceptPropertySuggestion") result = context.JUnitViewer.acceptPropertySuggestion(payload.query, payload.caret, payload.name);
else if (process.argv[2] === "propertyDisplayText") result = context.JUnitViewer.propertyDisplayText(payload.value);
else if (process.argv[2] === "propertyDisplayCrop") result = context.JUnitViewer.propertyDisplayCrop(payload.value);
else if (process.argv[2] === "propertyValueClick") result = context.JUnitViewer.propertyValueClick(payload.expanded, payload.crop);
else if (process.argv[2] === "histogramTabView") result = context.JUnitViewer.histogramTabView(payload.selected);
else if (process.argv[2] === "histogramMetricsText") result = context.JUnitViewer.histogramMetricsText(payload.values);
else if (process.argv[2] === "histogramCardToggle") result = context.JUnitViewer.histogramCardToggle(payload.expanded, payload.insideGraph, payload.quickQueryOn);
else if (process.argv[2] === "quickRangeMarks") result = context.JUnitViewer.quickRangeMarks(payload.session, payload.hoverValue);
else if (process.argv[2] === "quickQueryHoverValue") result = context.JUnitViewer.quickQueryHoverValue(payload.pointerX, payload.padLeft, payload.plotWidth, payload.lo, payload.hi, payload.barValue);
else if (process.argv[2] === "quickQueryStep") result = context.JUnitViewer.quickQueryStep(payload.session, payload.click);
else if (process.argv[2] === "runRowSelected") result = context.JUnitViewer.runRowSelected(payload.rowIndex, payload.openedIndex);
else if (process.argv[2] === "rebuildRunXml") result = context.JUnitViewer.rebuildRunXml(payload.run);
else throw new Error("unknown operation");
process.stdout.write(process.argv[2] === "svgChart" || process.argv[2] === "histogram" || process.argv[2] === "overlayHistogram" ? result : JSON.stringify(result));
"""
    completed = subprocess.run(
        ["node", "-e", script, str(VIEWER_JS), operation],
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    if operation in {"svgChart", "histogram", "overlayHistogram"}:
        return completed.stdout
    return json.loads(completed.stdout)


def _write_recent_shortcut(link: Path, target: Path) -> None:
    """Write a small Windows shortcut whose local path is target."""
    target_bytes = str(target).encode("ascii") + b"\x00"
    header = bytearray(0x4C)
    header[0:4] = (0x4C).to_bytes(4, "little")
    header[4:20] = bytes.fromhex("0114020000000000c000000000000046")
    header[0x14:0x18] = (0x2).to_bytes(4, "little")
    suffix = b"\x00"
    volume = bytearray(0x11)
    volume[0:4] = (0x11).to_bytes(4, "little")
    volume[4:8] = (3).to_bytes(4, "little")
    path_offset = 0x1C + len(volume)
    suffix_offset = path_offset + len(target_bytes)
    info_size = suffix_offset + len(suffix)
    info = bytearray()
    info += info_size.to_bytes(4, "little")
    info += (0x1C).to_bytes(4, "little")
    info += (0x1).to_bytes(4, "little")
    info += (0x1C).to_bytes(4, "little")
    info += path_offset.to_bytes(4, "little")
    info += (0).to_bytes(4, "little")
    info += suffix_offset.to_bytes(4, "little")
    info += volume
    info += target_bytes
    info += suffix
    link.write_bytes(bytes(header) + bytes(info))


def test_locate_captures_the_uploaded_evidence_path_from_a_recent_shortcut(tmp_path: Path, monkeypatch):
    from pytest_junit_viewer import helper

    evidence = tmp_path / "bench" / "evidence"
    run = evidence / "chat.da54.fullcoldstart-20261218T132231-329d7b"
    run.mkdir(parents=True)
    report = run / "results.xml"
    report.write_text("<testsuite name='run'></testsuite>", encoding="utf-8")
    files = [{"path": "evidence/" + run.name + "/results.xml", "size": report.stat().st_size}]

    recent = tmp_path / "Recent"
    recent.mkdir()
    _write_recent_shortcut(recent / "results.xml.lnk", report)

    fake_home = tmp_path / "home"
    recent_dir = fake_home / "AppData" / "Roaming" / "Microsoft" / "Windows" / "Recent"
    recent_dir.mkdir(parents=True)
    _write_recent_shortcut(recent_dir / "results.xml.lnk", report)
    monkeypatch.setattr(helper.sys, "platform", "win32")
    monkeypatch.setattr(helper.Path, "home", classmethod(lambda cls: fake_home))
    monkeypatch.setattr(helper, "_browser_last_directories", lambda: [])
    monkeypatch.setattr(helper, "_likely_parents", lambda: [])
    found = helper.locate_evidence_folder("evidence", files)
    assert found == evidence.resolve()
    html = render_page()
    assert 'id="run-evidence-path"' not in html
    assert "openRunXml" in html


def test_locate_does_not_pick_a_lookalike_evidence_folder(tmp_path: Path, monkeypatch):
    from pytest_junit_viewer import helper

    uploaded = tmp_path / "uploaded" / "evidence"
    other = tmp_path / "other" / "evidence"
    run_name = "chat.da54.fullcoldstart-20261218T132231-329d7b"
    for root in (uploaded, other):
        run = root / run_name
        run.mkdir(parents=True)
        (run / "results.xml").write_text("<testsuite name='run'></testsuite>", encoding="utf-8")
    report = uploaded / run_name / "results.xml"
    files = [{"path": "evidence/" + run_name + "/results.xml", "size": report.stat().st_size}]

    fake_home = tmp_path / "home"
    recent_dir = fake_home / "AppData" / "Roaming" / "Microsoft" / "Windows" / "Recent"
    recent_dir.mkdir(parents=True)
    _write_recent_shortcut(recent_dir / "results.xml.lnk", report)
    monkeypatch.setattr(helper.sys, "platform", "win32")
    monkeypatch.setattr(helper.Path, "home", classmethod(lambda cls: fake_home))
    monkeypatch.setattr(helper, "_browser_last_directories", lambda: [])
    monkeypatch.setattr(helper, "_likely_parents", lambda: [tmp_path / "other", tmp_path / "uploaded"])
    found = helper.locate_evidence_folder("evidence", files)
    assert found == uploaded.resolve()


def test_run_tool_rebuilds_junit_xml_and_path_line_is_gone():
    report = (EVIDENCE / "2026-01-12" / "results.xml").read_text(encoding="utf-8")
    model = _run_page_script(
        "buildModel",
        {"files": [{"path": "evidence/chat.da54.fullcoldstart-20261218T132231-329d7b/results.xml", "text": report}]},
    )
    run = model["runs"][0]
    assert run["label"] == "chat.da54.fullcoldstart-20261218T132231-329d7b"
    xml = _run_page_script("rebuildRunXml", {"run": run})
    assert xml.startswith("<?xml")
    assert "<testsuite" in xml
    assert 'name="test_voltage"' in xml
    assert 'name="measurement"' in xml
    assert "voltage above the upper boundary" in xml
    html = render_page()
    assert 'id="run-evidence-path"' not in html
    assert "The evidence folder path is not known yet." not in html
    assert "rebuildRunXml" in html
    assert "openRunXml" in html
    assert "openRunFolder" in html
    assert "window.open" in html
    assert 'label[for="folder"]' in html
    assert "chooseEvidenceFolder" not in html


def test_runs_popup_has_xml_and_folder_icons():
    html = render_page()
    assert "Open run XML" in html
    assert "Open run folder" in html
    assert "openRunXml" in html
    assert "openRunFolder" in html
    assert "http://127.0.0.1:8766/open-folder" in html
    assert "http://127.0.0.1:8766/locate-folder" in html
    assert "http://127.0.0.1:8766/confirm-folder" in html
    assert 'id="run-evidence-path"' not in html
    assert "The evidence folder path is not known yet." not in html
    assert 'setToolIcon(xml, "Open run XML", TOOL_ICONS.xml)' in html
    assert 'setToolIcon(folder, "Open run folder", TOOL_ICONS.folder)' in html
    xml_at = html.index('setToolIcon(xml, "Open run XML"')
    folder_at = html.index('setToolIcon(folder, "Open run folder"')
    star_at = html.index("line.appendChild(star);")
    assert xml_at < folder_at < star_at
    assert "chooseEvidenceFolder" not in html


def test_iteration_property_counts_distinct_iterations():
    shared = """<?xml version="1.0" encoding="utf-8"?>
<testsuite name="pytest" tests="8" timestamp="2026-01-12T08:00:00" hostname="bench">
  <testcase classname="bench" name="test_pass_a" time="0.01">
    <properties><property name="loop_iteration" value="1"/></properties>
  </testcase>
  <testcase classname="bench" name="test_pass_b" time="0.01">
    <properties><property name="loop_iteration" value="1"/></properties>
  </testcase>
  <testcase classname="bench" name="test_fail_a" time="0.01">
    <properties><property name="iteration" value="2"/></properties>
  </testcase>
  <testcase classname="bench" name="test_fail_b" time="0.01">
    <properties><property name="iteration" value="2"/></properties>
    <failure message="no">failed</failure>
  </testcase>
  <testcase classname="bench" name="test_error_a" time="0.01">
    <properties><property name="iteration" value="3"/></properties>
    <error message="boom">error</error>
  </testcase>
  <testcase classname="bench" name="test_error_b" time="0.01">
    <properties><property name="iteration" value="3"/></properties>
  </testcase>
  <testcase classname="bench" name="test_skip_a" time="0.01">
    <properties><property name="iteration" value="4"/></properties>
    <skipped message="later"/>
  </testcase>
  <testcase classname="bench" name="test_plain" time="0.01"/>
</testsuite>
"""
    plain = """<?xml version="1.0" encoding="utf-8"?>
<testsuite name="pytest" tests="2" timestamp="2026-01-11T08:00:00" hostname="bench">
  <testcase classname="bench" name="test_ok" time="0.01"/>
  <testcase classname="bench" name="test_bad" time="0.01"><failure message="no">failed</failure></testcase>
</testsuite>
"""
    model = _run_page_script(
        "buildModel",
        {
            "files": [
                {"path": "evidence/shared/junit.xml", "text": shared},
                {"path": "evidence/plain/junit.xml", "text": plain},
            ]
        },
    )
    by_label = {run["label"]: run for run in model["runs"]}
    summary = by_label["shared"]["summary"]
    assert summary["passed"] == 1
    assert summary["failed"] == 1
    assert summary["errors"] == 1
    assert summary["skipped"] == 1
    assert summary["total"] == 4
    assert by_label["plain"]["summary"]["passed"] == 1
    assert by_label["plain"]["summary"]["failed"] == 1
    assert by_label["plain"]["summary"]["total"] == 2
    counts = _run_page_script(
        "statusFilterCounts",
        {"tests": by_label["shared"]["tests"], "selection": "", "query": ""},
    )
    assert counts == {"all": 4, "passed": 1, "failed": 1, "error": 1, "skipped": 1}
    groups = _run_page_script("groupRuns", {"runs": model["runs"]})
    rows = {row["id"]: row for group in groups for row in group["rows"]}
    assert rows["shared"]["passed"] == 1
    assert rows["shared"]["other"] == 3
    assert rows["plain"]["passed"] == 1
    assert rows["plain"]["other"] == 1


def test_following_testcases_belong_to_the_coldstart_iteration():
    report = """<?xml version="1.0" encoding="utf-8"?>
<testsuite name="pytest" tests="6" timestamp="2026-12-18T13:22:31" hostname="bench">
  <testcase classname="bench" name="test_before" time="0.01"/>
  <testcase classname="bench" name="test_coldstart" time="0.01">
    <properties><property name="coldstart_iteration" value="1"/></properties>
  </testcase>
  <testcase classname="bench" name="test_fan_tray_after_coldstart[coldstart-run-01-FAN1]" time="0.01"/>
  <testcase classname="bench" name="test_fan_tray_after_coldstart[coldstart-run-01-FAN2]" time="0.01">
    <failure message="fan">failed</failure>
  </testcase>
  <testcase classname="bench" name="test_fan_tray_after_coldstart[coldstart-run-01-FAN3]" time="0.01"/>
  <testcase classname="bench" name="test_fan_tray_after_coldstart[coldstart-run-01-FAN4]" time="0.01"/>
</testsuite>
"""
    model = _run_page_script(
        "buildModel",
        {"files": [{"path": "evidence/coldstart/junit.xml", "text": report}]},
    )
    run = model["runs"][0]
    summary = run["summary"]
    assert summary["passed"] == 1
    assert summary["failed"] == 1
    assert summary["errors"] == 0
    assert summary["skipped"] == 0
    assert summary["total"] == 2
    counts = _run_page_script(
        "statusFilterCounts",
        {"tests": run["tests"], "selection": "", "query": ""},
    )
    assert counts == {"all": 2, "passed": 1, "failed": 1, "error": 0, "skipped": 0}
    groups = _run_page_script("groupRuns", {"runs": model["runs"]})
    row = groups[0]["rows"][0]
    assert row["passed"] == 1
    assert row["other"] == 1


def test_old_single_histogram_view_loads_as_one_custom_histogram(tmp_path: Path):
    from pytest_junit_viewer.view_store import load_view

    target = tmp_path / "view.json"
    target.write_text(
        json.dumps(
            {
                "properties": {"measured": "shown"},
                "favourites": ["2026-01-12"],
                "histogramProperties": ["measured", "target"],
            }
        ),
        encoding="utf-8",
    )
    loaded = load_view(target)
    assert loaded["histogramProperties"] == ["measured", "target"]
    assert loaded["customHistograms"] == [["measured", "target"]]
    assert loaded["properties"]["measured"] == "shown"
    assert loaded["favourites"] == ["2026-01-12"]
    cleaned = _run_page_script(
        "normalizeView",
        {"view": {"histogramProperties": ["measured", "target"]}},
    )
    assert cleaned["customHistograms"] == [["measured", "target"]]


def test_two_custom_histograms_save_without_clobbering_the_view(tmp_path: Path):
    from pytest_junit_viewer.view_store import load_view, save_view

    target = tmp_path / "view.json"
    save_view(
        {
            "properties": {"measured": "shown", "target": "hidden"},
            "favourites": ["2026-01-12"],
        },
        target,
    )
    saved = save_view(
        {"customHistograms": [["measured", "target"], ["odf_seconds"]]},
        target,
    )
    assert saved["customHistograms"] == [["measured", "target"], ["odf_seconds"]]
    assert saved["histogramProperties"] == ["measured", "target"]
    assert saved["properties"]["measured"] == "shown"
    assert saved["properties"]["target"] == "hidden"
    assert saved["favourites"] == ["2026-01-12"]
    kept = save_view({"properties": {"min": "shown"}}, target)
    assert kept["customHistograms"] == [["measured", "target"], ["odf_seconds"]]
    assert kept["favourites"] == ["2026-01-12"]
    assert load_view(target)["customHistograms"] == [["measured", "target"], ["odf_seconds"]]
    cleaned = _run_page_script(
        "normalizeView",
        {"view": {"customHistograms": [["measured", "target"], ["odf_seconds", "odf_seconds"]]}},
    )
    assert cleaned["customHistograms"] == [["measured", "target"], ["odf_seconds"]]
    html = render_page()
    assert "customHistograms" in html
    assert "Add histogram" in html


def test_ipmi_sel_histogram_uses_boot_state_step_times():
    sel = "\n".join(
        [
            "1 | 12/22/26 | 11:47:09 UTC | OEM System Event #0x02 | 0xA0 - Boot State 0x0002 | Asserted",
            "2 | 12/22/26 | 11:47:31 UTC | OEM System Event #0x05 | 0xA3 - BIST State 0x0040 | Asserted",
            "3 | 12/22/26 | 11:47:31 UTC | OEM System Event #0x02 | 0xA0 - Boot State 0x0003 | Asserted",
            "4 | 12/22/26 | 11:47:34 UTC | OEM System Event #0x02 | 0xA0 - Boot State 0x0004 | Asserted",
            "5 | 12/22/26 | 11:47:35 UTC | OEM System Event #0x02 | 0xA0 - Boot State 0x0005 | Asserted",
            "6 | 12/22/26 | 11:47:37 UTC | OEM System Event #0x02 | 0xA0 - Boot State 0x0006 | Asserted",
            "7 | 12/22/26 | 11:47:38 UTC | OEM System Event #0x05 | 0xA3 - BIST State 0x0001 | Asserted",
        ]
    )
    report = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<testsuite name="pytest" tests="1" timestamp="2026-12-22T11:47:09" hostname="bench">\n'
        '  <testcase classname="bench" name="test_boot" time="0.01">\n'
        "    <properties>\n"
        f'      <property name="H1_13.ipmi_sel" value="{sel.replace(chr(10), "&#10;")}"/>\n'
        '      <property name="odf_seconds" value="12"/>\n'
        "    </properties>\n"
        "  </testcase>\n"
        "</testsuite>\n"
    )
    model = _run_page_script(
        "buildModel",
        {"files": [{"path": "evidence/boot/junit.xml", "text": report}]},
    )
    series = _run_page_script(
        "numericSeries",
        {"runs": model["runs"], "kind": "classname", "value": "bench"},
    )
    by_name = {item["name"]: item["values"] for item in series}
    assert "H1_13.ipmi_sel" not in by_name
    assert by_name["2 -> 3 (0x0002 -> 0x0003)"] == [22]
    assert by_name["3 -> 4 (0x0003 -> 0x0004)"] == [3]
    assert by_name["4 -> 5 (0x0004 -> 0x0005)"] == [1]
    assert by_name["5 -> 6 (0x0005 -> 0x0006)"] == [2]
    assert by_name["odf_seconds"] == [12]
    overlay = _run_page_script("bootOverlay", {"series": series})
    names = [item["name"] for item in overlay]
    colors = [item["color"] for item in overlay]
    assert names == [
        "2 -> 3 (0x0002 -> 0x0003)",
        "3 -> 4 (0x0003 -> 0x0004)",
        "4 -> 5 (0x0004 -> 0x0005)",
        "5 -> 6 (0x0005 -> 0x0006)",
    ]
    assert len(set(colors)) == 4
    svg = _run_page_script("overlayHistogram", {"series": overlay, "scale": "linear"})
    for color in colors:
        assert color in svg
    html = render_page()
    assert "boot-legend" in html
    custom = _run_page_script(
        "customIpmiPlot",
        {"series": series, "name": "H1_13.ipmi_sel"},
    )
    assert [item["name"] for item in custom] == [
        "2 -> 3 (0x0002 -> 0x0003)",
        "3 -> 4 (0x0003 -> 0x0004)",
        "4 -> 5 (0x0004 -> 0x0005)",
        "5 -> 6 (0x0005 -> 0x0006)",
    ]
    assert len({item["color"] for item in custom}) == 4
    assert "customIpmiPlot" in html


def test_ipmi_sel_prefixes_are_counted_separately():
    def sel(gap):
        return "&#10;".join(
            [
                "1 | 12/22/26 | 11:47:09 UTC | OEM | 0xA0 - Boot State 0x0002 | Asserted",
                f"2 | 12/22/26 | 11:47:{9 + gap:02d} UTC | OEM | 0xA0 - Boot State 0x0003 | Asserted",
            ]
        )

    report = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<testsuite name="pytest" tests="1" timestamp="2026-12-22T11:47:09" hostname="bench">\n'
        '  <testcase classname="bench" name="test_boot" time="0.01">\n'
        "    <properties>\n"
        f'      <property name="H1_13.ipmi_sel" value="{sel(22)}"/>\n'
        f'      <property name="pcbu63-s1-mgmt.postboot.PH1_13.ipmi_sel" value="{sel(5)}"/>\n'
        "    </properties>\n"
        "  </testcase>\n"
        "</testsuite>\n"
    )
    model = _run_page_script(
        "buildModel",
        {"files": [{"path": "evidence/boot/junit.xml", "text": report}]},
    )
    series = _run_page_script(
        "numericSeries",
        {"runs": model["runs"], "kind": "classname", "value": "bench"},
    )
    by_source = {}
    for item in series:
        by_source.setdefault(item["source"], []).append(item)
    assert by_source["H1_13.ipmi_sel"][0]["values"] == [22]
    assert by_source["pcbu63-s1-mgmt.postboot.PH1_13.ipmi_sel"][0]["values"] == [5]
    first = _run_page_script("customIpmiPlot", {"series": series, "name": "H1_13.ipmi_sel"})
    second = _run_page_script(
        "customIpmiPlot",
        {"series": series, "name": "pcbu63-s1-mgmt.postboot.PH1_13.ipmi_sel"},
    )
    assert first[0]["values"] == [22]
    assert second[0]["values"] == [5]


def test_histogram_compare_splits_runs_by_suite_serial_number():
    def report(serial, measured):
        return (
            '<?xml version="1.0" encoding="utf-8"?>\n'
            '<testsuite name="pytest" tests="1" timestamp="2026-12-22T11:00:00" hostname="bench">\n'
            "  <properties>\n"
            f'    <property name="serial_number" value="{serial}"/>\n'
            "  </properties>\n"
            '  <testcase classname="bench" name="test_one" time="0.01">\n'
            "    <properties>\n"
            f'      <property name="measured" value="{measured}"/>\n'
            "    </properties>\n"
            "  </testcase>\n"
            "</testsuite>\n"
        )

    model = _run_page_script(
        "buildModel",
        {
            "files": [
                {"path": "evidence/run-a/junit.xml", "text": report("SN-A", "10")},
                {"path": "evidence/run-b/junit.xml", "text": report("SN-B", "20")},
            ]
        },
    )
    values = _run_page_script("suiteCompareValues", {"runs": model["runs"], "name": "serial_number"})
    assert values == ["SN-A", "SN-B"]
    group_a = _run_page_script(
        "runsForCompare",
        {"runs": model["runs"], "name": "serial_number", "values": ["SN-A"]},
    )
    group_b = _run_page_script(
        "runsForCompare",
        {"runs": model["runs"], "name": "serial_number", "values": ["SN-B"]},
    )
    assert [run["label"] for run in group_a] == ["run-a"]
    assert [run["label"] for run in group_b] == ["run-b"]
    series_a = _run_page_script("numericSeries", {"runs": group_a, "kind": "classname", "value": "bench"})
    series_b = _run_page_script("numericSeries", {"runs": group_b, "kind": "classname", "value": "bench"})
    assert next(item["values"] for item in series_a if item["name"] == "measured") == [10]
    assert next(item["values"] for item in series_b if item["name"] == "measured") == [20]
    assert _run_page_script("histogramHeight", {"compareOn": False}) == 300
    assert _run_page_script("histogramHeight", {"compareOn": True}) == 150
    html = render_page()
    assert 'id="compare-histograms"' in html


def test_histogram_compare_splits_runs_by_cutoff_date():
    def report(stamp, measured):
        return (
            '<?xml version="1.0" encoding="utf-8"?>\n'
            f'<testsuite name="pytest" tests="1" timestamp="{stamp}" hostname="bench">\n'
            '  <testcase classname="bench" name="test_one" time="0.01">\n'
            "    <properties>\n"
            f'      <property name="measured" value="{measured}"/>\n'
            "    </properties>\n"
            "  </testcase>\n"
            "</testsuite>\n"
        )

    model = _run_page_script(
        "buildModel",
        {
            "files": [
                {"path": "evidence/run-before/junit.xml", "text": report("2026-12-21T11:00:00", "10")},
                {"path": "evidence/run-on/junit.xml", "text": report("2026-12-22T08:00:00", "20")},
                {"path": "evidence/run-after/junit.xml", "text": report("2026-12-23T18:30:00", "30")},
            ]
        },
    )
    group_a = _run_page_script(
        "runsForDateCompare",
        {"runs": model["runs"], "cutoff": "2026-12-22", "side": "A"},
    )
    group_b = _run_page_script(
        "runsForDateCompare",
        {"runs": model["runs"], "cutoff": "2026-12-22", "side": "B"},
    )
    assert [run["label"] for run in group_a] == ["run-before"]
    assert [run["label"] for run in group_b] == ["run-on", "run-after"]
    series_a = _run_page_script("numericSeries", {"runs": group_a, "kind": "classname", "value": "bench"})
    series_b = _run_page_script("numericSeries", {"runs": group_b, "kind": "classname", "value": "bench"})
    assert next(item["values"] for item in series_a if item["name"] == "measured") == [10]
    assert next(item["values"] for item in series_b if item["name"] == "measured") == [20, 30]
    html = render_page()
    assert 'id="compare-cutoff"' in html
