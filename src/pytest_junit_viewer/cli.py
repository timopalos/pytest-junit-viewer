"""Write the self-contained HTML page. The evidence folder is chosen in that page."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import webbrowser
from pathlib import Path

from pytest_junit_viewer import __version__
from pytest_junit_viewer.viewer_page import render_page


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] == "helper":
        from pytest_junit_viewer.helper import main as helper_main

        return helper_main(args[1:])
    parser = argparse.ArgumentParser(
        prog="pytest-junit-viewer",
        description=(
            "Write one dark HTML page. Open it in Microsoft Edge and choose the "
            "evidence folder in the page. The command does not take that folder."
        ),
    )
    parser.add_argument(
        "-o",
        "--output",
        help="HTML file to write (default: pytest-junit-viewer.html in the current directory)",
    )
    parser.add_argument("--open", action="store_true", help="Open the HTML page in a browser")
    parser.add_argument("--version", action="store_true", help="Print the version and exit")
    parser.add_argument("paths", nargs="*", help=argparse.SUPPRESS)
    try:
        namespace = parser.parse_args(args)
    except SystemExit as exc:
        code = exc.code
        return code if isinstance(code, int) else 2
    if namespace.version:
        sys.stdout.write(__version__ + "\n")
        return 0
    if namespace.paths:
        sys.stderr.write(
            "The evidence folder is chosen in the HTML page, not on the command line. "
            "Run pytest-junit-viewer, open the HTML file, and use Choose evidence folder.\n"
        )
        return 2
    output = Path(namespace.output) if namespace.output else Path.cwd() / "pytest-junit-viewer.html"
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(render_page(), encoding="utf-8")
    except OSError as exc:
        sys.stderr.write(f"Cannot write {output}: {exc}\n")
        return 1
    resolved = output.resolve()
    sys.stdout.write(str(resolved) + "\n")
    from pytest_junit_viewer.helper import ensure_view_writer
    from pytest_junit_viewer.view_store import view_path

    sys.stdout.write(str(view_path()) + "\n")
    try:
        ensure_view_writer()
    except (OSError, RuntimeError) as exc:
        sys.stderr.write(str(exc) + "\n")
        return 1
    if namespace.open:
        open_in_browser(resolved.as_uri())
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
