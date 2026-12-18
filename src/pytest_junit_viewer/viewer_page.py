"""One self-contained HTML page. The evidence folder is chosen in the page."""

from __future__ import annotations

from importlib.resources import files

from pytest_junit_viewer.build_info import installed_build
from pytest_junit_viewer.theme import CSS

SCRIPT = files("pytest_junit_viewer").joinpath("viewer.js").read_text(encoding="utf-8")


def _esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def render_page() -> str:
    if "</script" in SCRIPT.lower():
        raise RuntimeError("The viewer script cannot contain a closing script tag.")
    build = _esc(str(installed_build()["label"]))
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>pytest junit viewer</title>
<style>
{CSS}
</style>
</head>
<body>
<div class="wrap">
<header class="top">
<div>
<h1>pytest junit viewer</h1>
<p id="build-number">Build {build}</p>
<p class="sub">This is the installed pytest-junit-viewer build. A newer install changes it. It is not read from the JUnit file.</p>
<p id="folder-label" class="sub">No evidence folder chosen yet.</p>
</div>
<button id="theme" type="button">Light theme</button>
</header>
<div class="controls">
<label class="button" for="folder">Choose evidence folder</label>
<input id="folder" type="file" webkitdirectory directory multiple>
<div class="run-picker">
<button type="button" id="run-trigger" aria-haspopup="dialog" aria-expanded="false">Select a run</button>
<input id="run" type="hidden" value="">
<div id="run-popup" class="run-popup" hidden>
<div class="run-backdrop" id="run-backdrop"></div>
<div class="run-dialog" role="dialog" aria-label="Choose a run">
<div class="run-dialog-head">
<strong>Runs</strong>
<button type="button" id="run-close">Close</button>
</div>
<div id="run-list"></div>
</div>
</div>
</div>
<label>Classname <select id="type"></select></label>
</div>
<p class="sub">Open this file in Microsoft Edge, including from a file:// address. Choose the evidence folder here. Each subfolder is one test run. The classname list is the testcase classnames on the selected run. The chart and the property table include every run that has that classname. Show and Hide save whether a property is shown. That file is in the user profile, not in this page. The page is dark by default.</p>
<p id="view-note" class="banner"></p>
<p id="error" class="banner"></p>
<section id="summary" class="summary" aria-label="Summary"></section>
<section id="suite-properties" class="suite-properties"></section>
<h2>Histograms across runs</h2>
<button id="y-scale" type="button">Log y-axis</button>
<p id="trend-caption" class="sub"></p>
<div id="stats" class="summary"></div>
<div id="trend" class="chart"></div>
<h2>Properties</h2>
<p class="sub">Property names for the selected classname. Show or Hide decides whether that property appears in the histograms and under each test. Every property starts hidden. The choice is saved as shown or hidden, without the property values.</p>
<div id="property-changes"></div>
<h2>This run</h2>
<div id="run-charts"></div>
<h2>Tests</h2>
<div class="filters">
<button type="button" data-filter="all" class="is-active">All</button>
<button type="button" data-filter="passed">Passed</button>
<button type="button" data-filter="failed">Failed</button>
<button type="button" data-filter="error">Errors</button>
<button type="button" data-filter="skipped">Skipped</button>
</div>
<div class="filter-row">
<label>Test numbers <input id="test-numbers" type="text" value="01" placeholder="01 or 1, 3-5, 10"></label>
<button id="show-all-tests" type="button">All tests</button>
</div>
<div class="filter-row">
<label>Property query <span class="suggest-wrap"><input id="property-query" type="text" value="" placeholder="odf_seconds &gt;= 95 AND status = PASS" autocomplete="off"><div id="property-suggest" class="suggest" hidden></div></span></label>
</div>
<p id="property-query-note" class="query-hint"></p>
<p id="test-filter-note" class="sub">Showing tests 01. Clear the box or choose All tests to list every test. 1 and 01 match run-01 inside the test name, including names like test_reboot_sequence[pcbu63-s1-mgmt-run-01]. A property query uses = != &lt; &lt;= &gt; &gt;= with AND and OR. It applies together with the status tabs and the test numbers.</p>
<div id="tests"></div>
</div>
<script>
{SCRIPT}
</script>
</body>
</html>
"""
