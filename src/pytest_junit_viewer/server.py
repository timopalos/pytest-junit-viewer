"""Local server for multi-run evidence. Binds to loopback only."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from urllib.parse import urlparse

from pytest_junit_viewer.charts import ChartPoint, svg_chart
from pytest_junit_viewer.discover import discover, group_files
from pytest_junit_viewer.present import dumps, model_from_runs
from pytest_junit_viewer.theme import CSS
from pytest_junit_viewer import viewer_page

MAX_BODY = 20_000_000
LOOPBACK = {"127.0.0.1", "localhost", "::1"}


class ReusableServer(ThreadingHTTPServer):
    allow_reuse_address = True


def start_server(evidence: Path, host: str = "127.0.0.1", port: int = 8765) -> ReusableServer:
    if host not in LOOPBACK:
        raise ValueError("The viewer only binds to 127.0.0.1, localhost, or ::1.")
    evidence = evidence.resolve()
    handler = _handler(evidence)
    return ReusableServer((host, port), handler)


def render_viewer(model: dict) -> str:
    script = viewer_page.SCRIPT
    payload = dumps(model)
    path = model.get("evidence_path") or ""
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
<p id="evidence-path" class="sub">{_escape(str(path))}</p>
</div>
<button id="theme" type="button">Light theme</button>
</header>
<div class="controls">
<label class="button" for="folder">Choose evidence folder</label>
<input id="folder" type="file" webkitdirectory multiple>
<button id="reload" type="button">Reload served folder</button>
<label>Run <select id="run"></select></label>
<label>Test type <select id="type"></select></label>
</div>
<p class="sub">Pick a run and a test type (a measurement name or a classname). The trend covers that measurement on the selected run and every earlier run. The page is dark by default.</p>
<p id="error" class="banner"></p>
<section id="summary" class="summary" aria-label="Summary"></section>
<h2>Across runs</h2>
<p id="trend-caption" class="sub"></p>
<div id="stats" class="summary"></div>
<div id="trend" class="chart"></div>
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
<div id="tests"></div>
</div>
<script type="application/json" id="model">{payload}</script>
<script>
{script}
</script>
</body>
</html>
"""


def _escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _handler(evidence: Path):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            path = urlparse(self.path).path
            if path == "/":
                self._send(200, "text/html; charset=utf-8", render_viewer(self._folder_model()).encode("utf-8"))
                return
            if path == "/api/evidence":
                self._send(200, "application/json; charset=utf-8", dumps(self._folder_model()).encode("utf-8"))
                return
            self._send(404, "text/plain; charset=utf-8", b"not found")

        def do_POST(self) -> None:
            path = urlparse(self.path).path
            try:
                payload = self._read_json()
            except ValueError as exc:
                self._send(400, "text/plain; charset=utf-8", str(exc).encode("utf-8"))
                return
            if path == "/api/chart":
                svg = svg_chart(_chart_points(payload), title=str(payload.get("title") or "Measured value"))
                self._send(200, "application/json; charset=utf-8", dumps({"svg": svg}).encode("utf-8"))
                return
            if path == "/api/evidence":
                files = payload.get("files")
                if not isinstance(files, list):
                    self._send(400, "text/plain; charset=utf-8", b"files must be a list")
                    return
                parsed: list[tuple[str, str]] = []
                for item in files:
                    if not isinstance(item, dict):
                        continue
                    rel = item.get("path")
                    text = item.get("text")
                    if isinstance(rel, str) and isinstance(text, str):
                        parsed.append((rel, text))
                label = "Chosen folder"
                model = model_from_runs(label, group_files(parsed))
                self._send(200, "application/json; charset=utf-8", dumps(model).encode("utf-8"))
                return
            self._send(404, "text/plain; charset=utf-8", b"not found")

        def log_message(self, fmt: str, *args) -> None:
            return

        def _folder_model(self) -> dict:
            if not evidence.is_dir():
                return model_from_runs(str(evidence), [])
            return model_from_runs(str(evidence), discover(evidence))

        def _read_json(self) -> dict:
            raw_length = self.headers.get("Content-Length", "0")
            try:
                length = int(raw_length)
            except ValueError as exc:
                raise ValueError("Invalid Content-Length") from exc
            if length < 0 or length > MAX_BODY:
                raise ValueError("Request body is too large")
            raw = self.rfile.read(length)
            try:
                payload = json.loads(raw.decode("utf-8"))
            except (UnicodeError, json.JSONDecodeError) as exc:
                raise ValueError("Body is not JSON") from exc
            if not isinstance(payload, dict):
                raise ValueError("JSON body must be an object")
            return payload

        def _send(self, status: int, content_type: str, body: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

    return Handler


def _chart_points(payload: dict) -> list[ChartPoint]:
    raw_points = payload.get("points")
    if not isinstance(raw_points, list):
        return []
    points: list[ChartPoint] = []
    for item in raw_points[:500]:
        if not isinstance(item, dict):
            continue
        label = str(item.get("label") or "")[:80]
        points.append(
            ChartPoint(
                label=label,
                measured=_number(item.get("measured")),
                target=_number(item.get("target")),
                minimum=_number(item.get("minimum")),
                maximum=_number(item.get("maximum")),
            )
        )
    return points


def _number(value: object) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        from pytest_junit_viewer.measurements import parse_float

        return parse_float(value)
    return None
