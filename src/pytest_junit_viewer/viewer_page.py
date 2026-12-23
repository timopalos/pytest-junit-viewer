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
</div>
<button id="theme" type="button">Light theme</button>
</header>
<div class="controls">
<label class="button needs-folder" for="folder">Choose evidence folder</label>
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
<p id="run-folder-note" class="banner"></p>
<div id="run-list"></div>
</div>
</div>
</div>
<label>Classname <select id="type"></select></label>
</div>
<p id="view-note" class="banner"></p>
<p id="error" class="banner"></p>
<section id="summary" class="summary" aria-label="Summary"></section>
<section id="suite-properties" class="suite-properties"></section>
<section id="histogram-tabs" class="histogram-tabs">
<div class="chart-actions">
<button type="button" id="property-visibility" aria-haspopup="dialog" aria-expanded="false">Properties visibility</button>
<button type="button" id="compare-histograms" aria-haspopup="dialog" aria-expanded="false">Compare</button>
</div>
<div id="compare-popup" class="run-popup" hidden>
<div class="run-backdrop" id="compare-backdrop"></div>
<div class="run-dialog" role="dialog" aria-label="Compare histograms">
<div class="run-dialog-head">
<strong>Compare</strong>
<button type="button" id="compare-close">Close</button>
</div>
<label>Compare by <select id="compare-mode"><option value="property">Suite property</option><option value="date">Date</option></select></label>
<div id="compare-property-panel">
<label>Suite property <select id="compare-property"></select></label>
<div id="compare-values"></div>
</div>
<div id="compare-date-panel" hidden>
<label>Cutoff date <input type="date" id="compare-cutoff"></label>
<p class="sub">Runs before the cutoff date go to A. Runs on the cutoff date and after go to B.</p>
</div>
<button type="button" id="compare-off">Comparison off</button>
</div>
</div>
<div id="property-popup" class="run-popup" hidden>
<div class="run-backdrop" id="property-backdrop"></div>
<div class="run-dialog" role="dialog" aria-label="Properties visibility">
<div class="run-dialog-head">
<strong>Properties visibility</strong>
<button type="button" id="property-close">Close</button>
</div>
<div id="property-changes"></div>
</div>
</div>
<div class="tab-list" role="tablist" aria-label="Histograms">
<button type="button" id="tab-across" class="is-active" role="tab" aria-selected="true" aria-controls="panel-across">Across runs</button>
<button type="button" id="tab-run" role="tab" aria-selected="false" aria-controls="panel-run">This run</button>
</div>
<div id="panel-across" role="tabpanel" aria-labelledby="tab-across">
<p id="trend-caption" class="sub"></p>
<div id="stats" class="summary"></div>
<div id="dynamic-trend"></div>
<div id="trend" class="chart"></div>
</div>
<div id="panel-run" role="tabpanel" aria-labelledby="tab-run" hidden>
<div id="dynamic-run"></div>
<div id="run-charts"></div>
</div>
<div id="dynamic-popup" class="run-popup" hidden>
<div class="run-backdrop" id="dynamic-backdrop"></div>
<div class="run-dialog" role="dialog" aria-label="Add properties">
<div class="run-dialog-head">
<strong>Shown properties</strong>
<button type="button" id="dynamic-close">Close</button>
</div>
<div id="dynamic-choices"></div>
</div>
</div>
</section>
<h2 id="tests-heading">Tests</h2>
<div class="filters">
<button type="button" data-filter="all" class="is-active">All</button>
<button type="button" data-filter="passed">Passed</button>
<button type="button" data-filter="failed">Failed</button>
<button type="button" data-filter="error">Errors</button>
<button type="button" data-filter="skipped">Skipped</button>
</div>
<div class="filter-row">
<label>Test numbers <input id="test-numbers" type="text" value="" placeholder="01 or 1, 3-5, 10"></label>
<button id="show-all-tests" type="button">All tests</button>
</div>
<div class="filter-row property-query-row">
<label for="property-query">Property query</label>
<span class="suggest-wrap"><input id="property-query" type="text" value="" placeholder="odf_seconds &gt;= 95 AND status = PASS" autocomplete="off"><div id="property-suggest" class="suggest" hidden></div></span>
</div>
<p id="property-query-note" class="query-hint"></p>
<p id="test-filter-note" class="sub">Showing all tests. Clear the box or choose All tests to list every test. 1 and 01 match run-01 inside the test name, including names like test_reboot_sequence[pcbu63-s1-mgmt-run-01]. A property query uses = != &lt; &lt;= &gt; &gt;= with AND and OR. It applies together with the status tabs and the test numbers.</p>
<div id="tests"></div>
</div>
<script>
{SCRIPT}
</script>
</body>
</html>
"""
