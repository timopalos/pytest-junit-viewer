"""Command line for the single-file report and the local comparison server."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import webbrowser
from pathlib import Path

from pytest_junit_viewer import __version__
from pytest_junit_viewer.html_report import render_report
from pytest_junit_viewer.parse import JUnitParseError, parse_path
from pytest_junit_viewer.server import start_server

USAGE = """\
pytest-junit-viewer FILE [-o FILE.html] [--open]
pytest-junit-viewer serve EVIDENCE_FOLDER [--port PORT] [--no-open]

FILE is one pytest JUnit XML file. The command writes one HTML file next to it
(or to -o) and prints that path. EVIDENCE_FOLDER contains one subfolder per
test run. serve starts a page on 127.0.0.1 and opens it in Microsoft Edge on
Windows.
"""


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in {"-h", "--help"}:
        sys.stdout.write(USAGE)
        return 0 if args and args[0] in {"-h", "--help"} else 2
    if args[0] == "--version":
        sys.stdout.write(__version__ + "\n")
        return 0
    if args[0] == "serve":
        return _serve(args[1:])
    if args[0] == "report":
        return _report(args[1:])
    return _report(args)


def _report(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="pytest-junit-viewer", add_help=True)
    parser.add_argument("xml", help="pytest JUnit XML file")
    parser.add_argument("-o", "--output", help="HTML file to write")
    parser.add_argument("--open", action="store_true", help="Open the HTML report in a browser")
    try:
        namespace = parser.parse_args(argv)
    except SystemExit as exc:
        code = exc.code
        return code if isinstance(code, int) else 2
    xml_path = Path(namespace.xml)
    if xml_path.is_dir():
        sys.stderr.write(
            "This path is a folder. Compare runs with: pytest-junit-viewer serve "
            + str(xml_path)
            + "\n"
        )
        return 2
    if not xml_path.is_file():
        sys.stderr.write(f"Cannot find JUnit XML file: {xml_path}\n")
        return 2
    try:
        report = parse_path(xml_path)
    except JUnitParseError as exc:
        sys.stderr.write(str(exc) + "\n")
        return 1
    if namespace.output:
        output = Path(namespace.output)
    else:
        output = xml_path.with_suffix(".html")
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(render_report(report), encoding="utf-8")
    except OSError as exc:
        sys.stderr.write(f"Cannot write {output}: {exc}\n")
        return 1
    resolved = output.resolve()
    sys.stdout.write(str(resolved) + "\n")
    if namespace.open:
        open_in_browser(resolved.as_uri())
    return 0


def _serve(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="pytest-junit-viewer serve", add_help=True)
    parser.add_argument("evidence", help="Folder of run subfolders")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-open", action="store_true", help="Do not open a browser")
    try:
        namespace = parser.parse_args(argv)
    except SystemExit as exc:
        code = exc.code
        return code if isinstance(code, int) else 2
    evidence = Path(namespace.evidence)
    if not evidence.is_dir():
        sys.stderr.write(f"Evidence folder not found: {evidence}\n")
        return 2
    try:
        httpd = start_server(evidence, namespace.host, namespace.port)
    except OSError as exc:
        sys.stderr.write(f"Cannot listen on {namespace.host}:{namespace.port}: {exc}\n")
        return 1
    except ValueError as exc:
        sys.stderr.write(str(exc) + "\n")
        return 2
    host, port = httpd.server_address[:2]
    shown_host = "127.0.0.1" if host in {"::1", "0.0.0.0"} else host
    url = f"http://{shown_host}:{port}/"
    sys.stdout.write(url + "\n")
    sys.stdout.flush()
    if not namespace.no_open:
        open_in_browser(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        return 0
    finally:
        httpd.server_close()
    return 0


def open_in_browser(url: str) -> None:
    """Open Microsoft Edge on Windows. Elsewhere, open the default browser."""
    if sys.platform == "win32":
        for candidate in (
            os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
            os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
        ):
            if candidate and os.path.isfile(candidate):
                subprocess.Popen([candidate, url])
                return
    webbrowser.open(url)
