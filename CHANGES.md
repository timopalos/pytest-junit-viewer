# Changes

## 0.2.0

The evidence folder is chosen in the HTML page.

- `pytest-junit-viewer` writes one self-contained HTML file and prints its path. Optional `--output` and `--open`. It does not take a folder or a JUnit file.
- The page has the directory picker, the run selector, the test type selector, and the comparison charts. Microsoft Edge on Windows 10 can use that picker from `file://`. The page reads the chosen files in the browser.
- There is no local server and no CLI path for the evidence folder.
- The default theme is still dark. Light theme remains a button on the page.
- The page still searches each run subfolder, recursively and without case sensitivity, for `junit.xml`, `pytest.xml`, and `results.xml`.

### Verification

- `python -m pytest`: 11 passed.
- The page script, run without a server, loads `samples/evidence` and reports voltage 3.48 on 2026-01-12 as outside the 3.40 limit.

## 0.1.0

First version of pytest-junit-viewer.

- Python package in a `src` layout, MIT license, Python 3.10+, no runtime dependencies, not published to PyPI.
- `pytest-junit-viewer FILE` writes one self-contained HTML report and prints its path. Optional `--output` and `--open`.
- The report parses pytest `--junitxml` output: testsuites, testsuite, testcase, failure, error, skipped, time, classname, system-out, system-err, and properties.
- Summary counts are passed, failed, errors, skipped, total, and duration. Tests can be filtered by status. Each test shows its message and captured output.
- `pytest-junit-viewer serve EVIDENCE_FOLDER` starts a loopback server for a folder of run subfolders. It searches each run, recursively and without case sensitivity, for `junit.xml`, `pytest.xml`, and `results.xml`. The page can also pick a folder in Edge. `file://` cannot do that.
- Measured values, targets, and min/max limits are read from JUnit properties and from `key=value` text. The page compares one measurement or classname across the selected run and earlier runs, and charts the whole run. Charts are inline SVG. Stats are count, mean, sample standard deviation, min, max, and points outside the limits.
- The default theme is dark for the single-file report and the server page. Light theme is a button, not the default.
- `samples/junit.xml` and `samples/evidence/` are checked in. Tests cover parsing, discovery, charts, the HTML report, the CLI, and the local server.

### Verification

- `python -m pytest`: 11 passed.
- `pip install .` installs the `pytest-junit-viewer` command. `pytest-junit-viewer samples/junit.xml` writes an HTML file and prints its path.
- No regression recorded against an earlier version; this is the first commit of the package.
