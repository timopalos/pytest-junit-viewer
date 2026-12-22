"""Loopback helper that reads and writes the view settings file.

The HTML page loads the evidence folder itself. This helper stores
whether each property is shown or hidden, which runs are favourites,
and which properties are on the custom histogram.
It binds to 127.0.0.1.
"""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from pytest_junit_viewer.build_info import installed_build
from pytest_junit_viewer.view_store import load_view, save_view, view_path

HELPER_HOST = "127.0.0.1"
HELPER_PORT = 8766
MAX_BODY = 1_000_000


class ReusableServer(ThreadingHTTPServer):
    allow_reuse_address = True


def _accepts(url: str) -> bool:
    from urllib.request import urlopen

    try:
        with urlopen(url, timeout=0.3) as response:
            return response.status == 200
    except (OSError, ValueError):
        return False


def ensure_view_writer(
    port: int = HELPER_PORT,
    path: Path | None = None,
) -> subprocess.Popen[bytes] | None:
    """Start the loopback writer if it is not already running.

    Called when the HTML page is written or opened, so showing or hiding a
    property can save the view file without a second command. Returns the
    new process, or None when a writer is already accepting connections.
    """
    import subprocess
    import sys
    import time

    url = f"http://{HELPER_HOST}:{port}/view"
    if _accepts(url):
        return None
    command = [sys.executable, "-m", "pytest_junit_viewer.helper", "--port", str(port)]
    if path is not None:
        command.extend(["--view-file", str(path)])
    import os

    env = os.environ.copy()
    source = str(Path(__file__).resolve().parents[1])
    env["PYTHONPATH"] = source + os.pathsep + env.get("PYTHONPATH", "")
    process = subprocess.Popen(
        command,
        start_new_session=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=env,
    )
    for _ in range(50):
        if _accepts(url):
            return process
        time.sleep(0.05)
    process.terminate()
    raise RuntimeError("The view writer did not start.")


def start_helper(
    host: str = HELPER_HOST,
    port: int = HELPER_PORT,
    path: Path | None = None,
) -> ReusableServer:
    if host not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("The view helper only binds to loopback.")
    target = view_path() if path is None else Path(path)

    class Handler(BaseHTTPRequestHandler):
        def do_OPTIONS(self) -> None:
            self._send(204, b"", "text/plain; charset=utf-8")

        def do_GET(self) -> None:
            path = urlparse(self.path).path
            if path == "/build":
                body = json.dumps(installed_build()).encode("utf-8")
                self._send(200, body, "application/json; charset=utf-8")
                return
            if path != "/view":
                self._send(404, b"not found", "text/plain; charset=utf-8")
                return
            body = json.dumps(load_view(target)).encode("utf-8")
            self._send(200, body, "application/json; charset=utf-8")

        def do_POST(self) -> None:
            if urlparse(self.path).path != "/view":
                self._send(404, b"not found", "text/plain; charset=utf-8")
                return
            try:
                payload = self._json()
            except ValueError as exc:
                self._send(400, str(exc).encode("utf-8"), "text/plain; charset=utf-8")
                return
            saved = save_view(payload, target)
            self._send(200, json.dumps(saved).encode("utf-8"), "application/json; charset=utf-8")

        def log_message(self, fmt: str, *args) -> None:
            return

        def _json(self) -> dict:
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError as exc:
                raise ValueError("Invalid Content-Length") from exc
            if length < 0 or length > MAX_BODY:
                raise ValueError("Request body is too large")
            try:
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
            except (UnicodeError, json.JSONDecodeError) as exc:
                raise ValueError("Body is not JSON") from exc
            if not isinstance(payload, dict):
                raise ValueError("JSON body must be an object")
            return payload

        def _send(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

    return ReusableServer((host, port), Handler)


def main(argv: list[str] | None = None) -> int:
    import argparse
    import sys

    from pytest_junit_viewer.view_store import view_path as default_path

    parser = argparse.ArgumentParser(prog="pytest-junit-viewer helper")
    parser.add_argument("--host", default=HELPER_HOST)
    parser.add_argument("--port", type=int, default=HELPER_PORT)
    parser.add_argument("--view-file", default="")
    try:
        namespace = parser.parse_args(sys.argv[1:] if argv is None else argv)
    except SystemExit as exc:
        code = exc.code
        return code if isinstance(code, int) else 2
    target = Path(namespace.view_file) if namespace.view_file else default_path()
    try:
        httpd = start_helper(namespace.host, namespace.port, target)
    except OSError as exc:
        sys.stderr.write(f"Cannot listen on {namespace.host}:{namespace.port}: {exc}\n")
        return 1
    except ValueError as exc:
        sys.stderr.write(str(exc) + "\n")
        return 2
    host, port = httpd.server_address[:2]
    sys.stdout.write(f"http://{host}:{port}/view\n")
    sys.stdout.write(str(target) + "\n")
    sys.stdout.flush()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        return 0
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
