# pytest-junit-viewer

Open one dark HTML page, choose an evidence folder in that page, and compare pytest measurements across test runs. The CSS and the script are in the file. It does not load anything from a CDN. The evidence folder is still chosen in the page. A small helper stores whether each property is shown or hidden. The default theme is dark. A light theme is available from a button on the page and is not the default.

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

## Write the page

The command only writes the HTML file. It does not take the evidence folder.

```
pytest-junit-viewer
```

That writes `pytest-junit-viewer.html` in the current directory and prints its path. Open that file in Microsoft Edge on Windows 10, including as a `file://` URL. The layout fits a 1366px-wide window.

```
pytest-junit-viewer -o report.html
pytest-junit-viewer --open
```

`--open` is optional. On Windows it launches Microsoft Edge when Edge is installed. Otherwise it opens the default browser.

## Choose the folder in the page

The page has **Choose evidence folder**. That control is a directory picker (`webkitdirectory`), which Microsoft Edge on Windows 10 supports from `file://`. The page reads the files the browser gives it. Nothing is uploaded.

The top of the page always shows the build of this install: the package version, plus a git commit when the install or checkout has one. Installing a newer build changes that line. It is not taken from the JUnit file. Suite properties such as `BUILD_ID` stay in the property tables.

Pick a run. The classname list contains only testcase classnames on that run. Histograms and the full property table then cover every run that has the selected classname. Each histogram's x-axis runs from the smallest to the largest value in that plot. Each property row has Hide, and hidden properties can be shown again with Unhide. By default every property name and value is shown.

The shown or hidden setting, favourite runs, and custom histogram properties are saved in a file under your user profile, not in the package directory and not in browser storage. The file records the setting for each property, the run ids marked with a star, and the properties on the custom histogram. It does not store property values. On Windows the path is `%USERPROFILE%\.pytest-junit-viewer\view.json`. On other systems it is the same path under the home directory.

`pytest-junit-viewer` writes the page and starts the local writer that saves the view file. You do not run a second command. Show and Hide then update `%USERPROFILE%\.pytest-junit-viewer\view.json` (the same path under the home directory on other systems). Installing or upgrading the package does not create or overwrite that file. Starting the command only prints the path and reads the file; it does not replace saved shown or hidden choices. A later save adds new property names and keeps every choice already stored. Reinstalling the package does not delete that file.

The selected run also lists passed, failed, errors, skipped, total, and duration, with a status filter, each test's message, its property names and values, and captured output. Points outside the limits are marked on the chart.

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

Open the HTML page and choose `samples\evidence`.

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

The page is inline HTML, CSS, and JavaScript. Edge can open it with `file://`. It does not use modules, a CDN, or `fetch`. The folder picker and the charts run in the page. Charts are inline SVG. The layout is a 1200px column, so it stays readable at 1366px. CSS is limited to what Chromium Edge on Windows 10 supports (flexbox, CSS variables, inline SVG). The light theme is the **Light theme** button. The default background is dark (`#141820`) with light text, and chart series, targets, and limit bands use colors that stay visible on that background.

## Tests

```
python -m pip install pytest
python -m pytest
```

`pytest` is only needed to run this project's tests. It is not installed with the tool.
