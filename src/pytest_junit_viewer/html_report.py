"""Self-contained HTML report for one JUnit XML file."""

from __future__ import annotations

from pytest_junit_viewer.charts import svg_chart
from pytest_junit_viewer.parse import Report
from pytest_junit_viewer.present import (
    chart_points,
    escape,
    filter_buttons,
    format_duration,
    summary_cards,
    summary_dict,
    test_article,
)
from pytest_junit_viewer.theme import CSS, FILTER_SCRIPT


def render_report(report: Report) -> str:
    summary = summary_dict(report.tests, report.duration)
    source = report.source or "junit.xml"
    groups = chart_points(report.tests, lambda test: test.name or test.classname)
    charts = []
    for name, points in groups:
        charts.append('<section class="panel">')
        charts.append("<h3>" + escape(name) + "</h3>")
        charts.append('<div class="chart">')
        charts.append(svg_chart(points, title=name))
        charts.append("</div></section>")
    chart_html = ""
    if charts:
        chart_html = "<h2>Measurements</h2>" + "".join(charts)
    articles = "".join(test_article(test) for test in report.tests)
    if not articles:
        articles = '<p class="sub">This file has no test cases.</p>'
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>pytest junit report</title>
<style>
{CSS}
</style>
</head>
<body>
<div class="wrap">
<header class="top">
<div>
<h1>pytest junit report</h1>
<p class="sub">{escape(source)}</p>
</div>
<button id="theme" type="button">Light theme</button>
</header>
<p class="sub">Passed, failed, errors, skipped, total, and duration come from the test cases in this file. Duration uses the testsuite time when pytest wrote one. The page is dark by default. Multi-run comparison needs <b>pytest-junit-viewer serve</b> on an evidence folder; this file stands alone and opens from file://.</p>
<section class="summary" aria-label="Summary">
{summary_cards(summary)}
</section>
{chart_html}
<h2>Tests</h2>
<div class="filters">{filter_buttons()}</div>
<div id="tests">
{articles}
</div>
<p class="sub">Total duration {escape(format_duration(report.duration))}.</p>
</div>
<script>
{FILTER_SCRIPT}
</script>
</body>
</html>
"""
