# pytest-junit-viewer

Turn a pytest JUnit XML file into one dark HTML report, or compare measured values across a folder of test runs. The report is self-contained: the CSS and the script are in the file, and it does not load anything from a CDN. The default theme is dark. A light theme is available from a button on the page and is not the default.

Python 3.10 or newer. The installed tool uses only the Python standard library.

## Install

From this repository:

```
pip install "git+https://github.com/timopalos/pytest-junit-viewer"
uv tool install "git+https://github.com/timopalos/pytest-junit-viewer"
```

From a local checkout:

```
pip install .
uv pip install .
```

Nothing is published to PyPI.

## One JUnit file

```
pytest-junit-viewer junit.xml
```

That writes `junit.html` next to the XML file and prints the HTML path. Open that path in Microsoft Edge on Windows 10, including as a `file://` URL. The page fits a 1366px-wide window.

```
pytest-junit-viewer junit.xml -o report.html
pytest-junit-viewer junit.xml --open
```

`--open` is optional. On Windows it launches Microsoft Edge when Edge is installed. Otherwise it opens the default browser.

The page shows passed, failed, errors, skipped, total, and duration, a status filter, and each test's message and captured output. When a test carries a measured value, the page also draws that value against its target and limits.

## Evidence folder

A comparison needs more than one file, and `file://` cannot read a folder. Start the local server and point it at the evidence folder:

```
pytest-junit-viewer serve evidence
```

The command listens on `127.0.0.1` port 8765 and prints a URL such as `http://127.0.0.1:8765/`. If that port is already in use, pass `--port`. On Windows it opens that URL in Edge. Add `--no-open` to skip the browser. The server is loopback only.

The page can also switch folders with **Choose evidence folder**. That picker works from the local server. It does not work from a `file://` report.

Pick a run and a test type. A test type is either a measurement name or a classname. The trend uses the selected run and every earlier run, ordered by the testsuite timestamp. It plots the measured value, the target, and the min/max limits, and it lists the count, mean, sample standard deviation, minimum, maximum, and how many points sit outside the limits. A separate chart shows every measurement in the selected run. Points outside the limits are marked on the chart.

`samples/evidence` is a three-run example:

```
samples/evidence/
  junit.xml                         ignored (not inside a run folder)
  scratch/readme.xml                ignored (file name is not a report)
  2026-01-10/junit.xml
  2026-01-11/pytest.xml
  2026-01-12/results.xml
  2026-01-12/notes.xml              ignored (file name is not a report)
```

Search rules:

- Each immediate subfolder of the evidence folder is one run.
- The search walks that subfolder recursively and is case-insensitive.
- A report file must be named `junit.xml`, `pytest.xml`, or `results.xml`.
- Any other name is ignored. A report file placed directly in the evidence folder is ignored.
- If one run folder contains more than one report, the test cases are combined.

```
pytest-junit-viewer serve samples\evidence
```

## How pytest writes junit.xml

```
pytest --junitxml=junit.xml
```

On Windows the same flag works in `cmd` and PowerShell. pytest writes a `testsuites` / `testsuite` / `testcase` document. Failures and setup errors become `failure` and `error` elements. Skipped tests become `skipped`. Each case has `classname`, `name`, and `time`.

Captured output is not in the XML unless you ask for it. The viewer reads `system-out` and `system-err` when they are present:

```
pytest --junitxml=junit.xml -o junit_logging=out-err
```

Or in `pytest.ini`:

```
[pytest]
junit_logging = out-err
```

`record_property` still writes `<property>` elements (pytest may warn that this fixture prefers the `xunit1` family). The viewer reads those properties either way.

## Measurements

A test case can carry a measured value and a target or boundaries. The viewer looks at JUnit properties first, then `key=value` pairs in system-out, system-err, the failure/error/skipped message, and the message body. The first value for a field wins, so a property is not replaced by a later line of captured output.

Names are case-insensitive. In a property name, spaces, hyphens, and dots count as underscores (`lower-limit` matches `lower_limit`).

Measurement name, used as a test type:

- `measurement`
- `measurement_name`
- `metric`
- `test_type`
- `test_name`

Measured value: `measured`, `measured_value`, `actual`, `value`, `result`.

Target: `target`, `nominal`, `expected`, `setpoint`.

Lower limit: `min`, `minimum`, `lower`, `lower_limit`, `lsl`, `low`.

Upper limit: `max`, `maximum`, `upper`, `upper_limit`, `usl`, `high`.

In captured text and messages, write `measured=3.31` with a dot decimal. A unit after the number is ignored (`3.31 V`). A measurement name in text is a single token (`measurement=voltage`). Use a property when the name contains a space.

```python
def test_voltage(record_property):
    measured = 3.31
    record_property("measurement", "voltage")
    record_property("measured", f"{measured:.2f}")
    record_property("target", "3.30")
    record_property("min", "3.20")
    record_property("max", "3.40")
    assert 3.20 <= measured <= 3.40
```

Or, with `junit_logging=out-err`:

```python
def test_voltage():
    print("measurement=voltage measured=3.31 target=3.30 min=3.20 max=3.40")
```

`samples/junit.xml` is a single-file example with a pass, a failure, a setup error, a skip, captured output, and a voltage property. The evidence tree shows the same voltage drifting from 3.30 to 3.36 to 3.48, which is above the 3.40 limit.

## Edge on Windows 10

The single-file report is inline HTML, CSS, and JavaScript. Edge can open it with `file://`. It does not use modules, a CDN, or `fetch`. Charts are inline SVG. The layout is a 1200px column, so it stays readable at 1366px.

The multi-run page is the same dark theme, served over `http://127.0.0.1` so Edge can use the folder picker and ask the local server to draw charts. Both pages use CSS that Chromium Edge on Windows 10 supports (flexbox, CSS variables, inline SVG). The light theme is the **Light theme** button. The default background is dark (`#141820`) with light text, and chart series, targets, and limit bands use colors that stay visible on that background.

## Tests

```
python -m pip install pytest
python -m pytest
```

`pytest` is only needed to run this project's tests. It is not installed with the tool.
