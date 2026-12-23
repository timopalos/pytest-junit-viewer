"""Shared dark theme. Light is opt-in via body.light and is never the default."""

CSS = """
:root {
  color-scheme: dark;
  --bg: #141820;
  --card: #1e2430;
  --text: #e8eef7;
  --muted: #b7c3d4;
  --line: #2e3848;
  --grid: #3d4b61;
  --passed: #3ddc97;
  --failed: #ff7b7b;
  --error: #ffb020;
  --skipped: #9aa8bd;
  --measured: #79b8ff;
  --target: #e8eef7;
  --mean: #d2b4ff;
  --limit: #ffb020;
  --band: rgba(255, 176, 32, 0.28);
  --bad: #ff6b6b;
  --shadow: 0 1px 0 rgba(255, 255, 255, 0.04);
}
body.light {
  color-scheme: light;
  --bg: #f3f6fb;
  --card: #ffffff;
  --text: #1c2330;
  --muted: #3e4c62;
  --line: #d5dce8;
  --grid: #c3cedd;
  --passed: #0d8a52;
  --failed: #c62828;
  --error: #a15c00;
  --skipped: #4e5d73;
  --measured: #1565c0;
  --target: #1c2330;
  --mean: #6a3fb5;
  --limit: #a15c00;
  --band: rgba(161, 92, 0, 0.18);
  --bad: #c62828;
  --shadow: 0 1px 2px rgba(16, 24, 40, 0.06);
}
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body {
  background: var(--bg);
  color: var(--text);
  font-family: "Segoe UI", Tahoma, sans-serif;
  font-size: 16px;
  line-height: 1.45;
}
.wrap {
  max-width: 1200px;
  margin: 0 auto;
  padding: 24px 20px 48px;
}
header.top, .toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px 16px;
}
h1 { font-size: 28px; line-height: 1.2; margin: 0 0 4px; }
h2 { font-size: 22px; margin: 28px 0 12px; }
h3 { font-size: 18px; margin: 0 0 8px; word-break: break-word; }
p { margin: 0 0 8px; }
.sub { color: var(--muted); }
.suite-properties { margin: 0 0 8px; }
.suite-properties h2 { font-size: 18px; margin: 4px 0 8px; }
.summary, .stats {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin: 16px 0;
}
.stat {
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 10px;
  box-shadow: var(--shadow);
  min-width: 140px;
  flex: 1 1 140px;
  padding: 12px 14px;
}
.stat span, .stat .label {
  display: block;
  color: var(--muted);
  font-size: 13px;
  letter-spacing: 0.02em;
  text-transform: uppercase;
}
.stat strong {
  display: block;
  font-size: 22px;
  margin-top: 2px;
}
button.stat {
  color: inherit;
  text-align: left;
  font: inherit;
}
.filters, .controls {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  margin: 8px 0 16px;
}
.filters { margin-bottom: 8px; }
.filter-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  margin: 0 0 8px;
}
.filter-row label { flex: 1 1 280px; }
.suggest-wrap { position: relative; display: inline-block; min-width: 280px; max-width: 100%; }
.suggest-wrap input { width: 100%; }
.property-query-row { display: block; }
.property-query-row label { display: block; flex: none; margin: 0 0 6px; }
.property-query-row .suggest-wrap { display: block; width: 100%; min-width: 0; max-width: none; }
.property-query-row input[type="text"] { width: 100%; min-width: 0; max-width: none; }
.suggest {
  position: absolute;
  z-index: 12;
  left: 0;
  right: 0;
  top: calc(100% + 4px);
  background: var(--card);
  color: var(--text);
  border: 1px solid var(--line);
  border-radius: 8px;
  max-height: 220px;
  overflow: auto;
}
.suggest[hidden] { display: none; }
.suggest button {
  display: block;
  width: 100%;
  text-align: left;
  background: var(--card);
  border: 0;
  border-left: 3px solid transparent;
  border-radius: 0;
}
.suggest button:hover, .suggest button:focus { border-left-color: var(--measured); }
.query-hint { color: var(--error); margin: 0 0 8px; min-height: 0; }
button, .button, select, input[type="text"] {
  background: var(--card);
  color: var(--text);
  border: 1px solid var(--line);
  border-radius: 8px;
  font: inherit;
  padding: 8px 12px;
}
button, .button { cursor: pointer; }
button.is-active, .button.is-active { border-color: var(--measured); }
label.button.needs-folder {
  background: #f5d76e;
  color: #1a1400;
  border-color: #f5d76e;
  font-weight: 600;
}
.chart-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  margin: 0 0 12px;
}
.histogram-tabs { margin: 8px 0 16px; }
.tab-list { display: flex; flex-wrap: wrap; gap: 8px; margin: 0 0 12px; }
#panel-across[hidden], #panel-run[hidden] { display: none; }
select, input[type="text"] { max-width: 100%; }
input[type="text"] { min-width: 180px; }
button:focus, select:focus, input:focus, .button:focus {
  outline: 2px solid var(--measured);
  outline-offset: 2px;
}
.panel, article.test {
  background: var(--card);
  border: 1px solid var(--line);
  border-left-width: 4px;
  border-radius: 10px;
  padding: 14px 16px;
  margin: 0 0 12px;
}
.card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}
.card-head h3 { flex: 1 1 auto; margin: 0 0 8px; }
.show-card-properties, .copy-syslog { flex: 0 0 auto; margin: 0; }
.card-head .copy-syslog { margin-right: 8px; }
.run-popup[hidden] { display: none; }
.run-popup { position: fixed; inset: 0; z-index: 30; }
.run-backdrop { position: absolute; inset: 0; background: rgba(0, 0, 0, 0.55); }
.run-dialog {
  position: relative;
  width: min(640px, calc(100% - 32px));
  margin: 10vh auto;
  background: var(--card);
  color: var(--text);
  border: 1px solid var(--line);
  border-radius: 12px;
  max-height: 70vh;
  overflow: auto;
  padding: 12px 16px 16px;
}
.run-dialog-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 8px;
}
.run-divider {
  color: var(--muted);
  font-size: 13px;
  margin: 14px 0 6px;
}
.run-choice {
  display: flex;
  align-items: stretch;
  gap: 6px;
  margin: 0 0 6px;
}
.run-row {
  display: block;
  flex: 1 1 auto;
  width: auto;
  text-align: left;
  margin: 0;
}
.run-row.is-selected { border-color: var(--measured); font-weight: 700; }
.run-passed { color: var(--passed); }
.run-other { color: var(--failed); }
.run-folder, .run-xml { flex: 0 0 auto; }
.run-star {
  flex: 0 0 auto;
  min-width: 41.19px;
  color: var(--muted);
  font-size: 20px;
  line-height: 1;
}
.run-star.is-favourite { color: #f5d76e; }
#run-trigger {
  min-width: 220px;
  text-align: left;
  display: inline-flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
#run-trigger .run-trigger-label { flex: 1 1 auto; }
#run-trigger .run-favourite {
  flex: 0 0 auto;
  margin-left: auto;
  color: #f5d76e;
  font-size: 18px;
  line-height: 1;
}
article.test[data-status="passed"] { border-left-color: var(--passed); }
article.test[data-status="failed"] { border-left-color: var(--failed); }
article.test[data-status="error"] { border-left-color: var(--error); }
article.test[data-status="skipped"] { border-left-color: var(--skipped); }
.is-hidden { display: none; }
.meta { color: var(--muted); font-size: 14px; margin: 0 0 8px; }
.test-times { color: var(--muted); font-size: 14px; margin: 0 0 4px; }
.test-start.is-syslog-pick, .test-end.is-syslog-pick { color: #f5d76e; }
.measure {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 16px;
  margin: 8px 0;
}
.measure b { font-weight: 600; }
.outside-text { color: var(--bad); font-weight: 600; }
pre {
  white-space: pre-wrap;
  word-break: break-word;
  background: var(--bg);
  color: var(--text);
  border-radius: 8px;
  padding: 12px;
  margin: 8px 0 0;
  max-height: 240px;
  overflow: auto;
}
.chart { width: 100%; margin: 0 0 12px; }
.compare-value { display: flex; gap: 8px; align-items: center; margin: 6px 0; }
.compare-value button.is-active { font-weight: 700; }
#compare-property, #compare-mode, #compare-cutoff { margin: 8px 0; }
#compare-date-panel[hidden], #compare-property-panel[hidden] { display: none; }
.chart[hidden] { display: none; }
.histogram-card { cursor: pointer; }
.hist-metrics { color: var(--muted); margin: 0 0 8px; }
.quick-query, .y-scale { margin: 0 8px 8px 0; }
.histogram-tools {
  display: flex;
  align-items: stretch;
  gap: 8px;
  margin: 0 0 8px;
}
.histogram-tools .quick-query, .histogram-tools .y-scale, .histogram-tools .zoom-tool { margin: 0; }
.histogram-card:not(.is-expanded) .histogram-tools { display: none; }
button.tool-icon, label.button.tool-icon {
  width: 52px;
  height: 41.19px;
  padding: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  box-sizing: border-box;
}
label.button.needs-folder.tool-icon { color: #1a1400; }
button.y-scale {
  width: 41.19px;
  height: 41.19px;
  box-sizing: border-box;
  padding: 2px;
  display: inline-flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  line-height: 1.05;
  font-size: 11px;
}
button.zoom-tool[hidden] { display: none; }
button.zoom-tool {
  height: 41.19px;
  width: 52px;
  margin: 0 0 8px;
  padding: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--text);
}
button.zoom-tool.is-active { border-color: var(--measured); }
.quick-line { stroke: var(--text); stroke-width: 1.5; stroke-dasharray: 4 3; }
.quick-range { fill: #f5d76e; }
.chart svg { width: 100%; height: auto; display: block; overflow: hidden; }
.series { fill: none; stroke: var(--measured); stroke-width: 2.5; }
.target { fill: none; stroke: var(--target); stroke-width: 2; stroke-dasharray: 6 4; }
.mean { fill: none; stroke: var(--mean); stroke-width: 2; stroke-dasharray: 2 4; }
.band { fill: var(--band); stroke: var(--limit); stroke-width: 1; }
.grid { stroke: var(--grid); stroke-width: 1; }
.point { fill: var(--measured); }
.bar { fill: var(--measured); }
.dynamic-picks { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin: 0 0 8px; }
.dynamic-legend {
  display: flex;
  flex-direction: column;
  gap: 6px;
  list-style: none;
  padding: 0;
  margin: 0 0 8px;
  color: var(--text);
}
.dynamic-legend li {
  display: flex;
  align-items: center;
  gap: 8px;
}
.dynamic-legend .dynamic-remove { margin-left: auto; }
.boot-legend {
  display: flex;
  flex-direction: column;
  gap: 6px;
  list-style: none;
  padding: 0;
  margin: 0 0 8px;
  color: var(--text);
}
.boot-legend li {
  display: flex;
  align-items: center;
  gap: 8px;
}
.boot-legend span,
.dynamic-legend span {
  display: inline-block;
  width: 12px;
  height: 12px;
  margin-right: 6px;
  border-radius: 2px;
  vertical-align: -1px;
}
.point.outside { fill: var(--bad); }
.chart-label {
  fill: var(--muted);
  font-size: 12px;
  font-family: "Segoe UI", Tahoma, sans-serif;
}
#folder {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  border: 0;
}
.banner {
  color: var(--bad);
  min-height: 1.2em;
}
#summary > div:not(.stat) { flex: 1 1 100%; }
table.props, table.changes {
  width: 100%;
  border-collapse: collapse;
  margin: 8px 0 12px;
  background: var(--card);
  color: var(--text);
}
table.props th, table.props td, table.changes th, table.changes td {
  border: 1px solid var(--line);
  padding: 6px 8px;
  text-align: left;
  vertical-align: top;
  word-break: break-word;
}
table.props th, table.changes th {
  color: var(--muted);
  font-weight: 600;
}
td.property-value { white-space: pre-wrap; }
td.property-value.is-cropped { cursor: pointer; }
ul.property-toggles { list-style: none; padding: 0; margin: 0; }
ul.property-toggles li {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--card);
  color: var(--text);
  padding: 8px 12px;
  margin: 0 0 8px;
}
ul.property-toggles span.is-shown { font-weight: 700; }
table.changes tr.changed td {
  background: rgba(255, 176, 32, 0.16);
}
body.light table.changes tr.changed td {
  background: rgba(161, 92, 0, 0.12);
}
"""

FILTER_SCRIPT = """
(function () {
  var theme = document.getElementById("theme");
  if (theme) {
    theme.addEventListener("click", function () {
      if (document.body.className === "light") {
        document.body.className = "";
        theme.textContent = "Light theme";
      } else {
        document.body.className = "light";
        theme.textContent = "Dark theme";
      }
    });
  }
  var buttons = document.querySelectorAll("[data-filter]");
  for (var i = 0; i < buttons.length; i++) {
    buttons[i].addEventListener("click", function () {
      var status = this.getAttribute("data-filter");
      var all = document.querySelectorAll("[data-filter]");
      for (var j = 0; j < all.length; j++) {
        if (all[j].getAttribute("data-filter") === status) {
          all[j].classList.add("is-active");
        } else {
          all[j].classList.remove("is-active");
        }
      }
      var tests = document.querySelectorAll("article.test");
      for (var k = 0; k < tests.length; k++) {
        var show = status === "all" || tests[k].getAttribute("data-status") === status;
        if (show) {
          tests[k].classList.remove("is-hidden");
        } else {
          tests[k].classList.add("is-hidden");
        }
      }
    });
  }
})();
"""
