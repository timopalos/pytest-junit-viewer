"""Loopback helper that reads and writes the view settings file.

The HTML page loads the evidence folder itself. This helper stores
whether each property is shown or hidden, which runs are favourites,
and which properties are on the custom histogram. It can also choose
an evidence folder and open one run folder in the file manager.
It binds to 127.0.0.1.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from pytest_junit_viewer.build_info import installed_build
from pytest_junit_viewer.discover import JUNIT_FILENAMES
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


def evidence_payload(root: Path) -> dict[str, object]:
    """Return the absolute evidence path and the report files inside it."""
    folder = Path(root).resolve()
    if not folder.is_dir():
        raise NotADirectoryError(str(folder))
    files: list[dict[str, str]] = []
    for child in sorted(folder.iterdir(), key=lambda item: item.name.lower()):
        if not child.is_dir() or child.name.startswith("."):
            continue
        for dirpath, dirnames, filenames in os.walk(child, followlinks=False):
            dirnames[:] = sorted(name for name in dirnames if not name.startswith("."))
            for filename in sorted(filenames):
                if filename.lower() not in JUNIT_FILENAMES:
                    continue
                full = Path(dirpath) / filename
                if full.is_symlink():
                    continue
                relative = full.resolve().relative_to(folder).as_posix()
                files.append({"path": relative, "text": full.read_text(encoding="utf-8")})
    return {"path": str(folder), "label": folder.name, "files": files}


def evidence_matches(root: Path, name: str, files: list[dict[str, object]]) -> bool:
    """True when this folder is the evidence folder that was loaded."""
    folder = Path(root)
    if not folder.is_dir() or folder.name != name:
        return False
    wanted = _relative_reports(name, files)
    return bool(wanted) and _folder_matches(folder, wanted)


def locate_evidence_folder(
    name: str,
    files: list[dict[str, object]],
    roots: list[Path] | None = None,
) -> Path | None:
    """Find the picked evidence folder from its name and report file sizes.

    Checks the last browser folder, recent shortcut targets, and a shallow
    set of likely parents. It does not walk home or every drive, and it
    does not start PowerShell to read those shortcuts.
    """
    if not isinstance(name, str) or not name.strip() or "/" in name or "\\" in name:
        return None
    wanted = _relative_reports(name, files)
    if not wanted:
        return None
    folder_name = name.strip()
    if roots is not None:
        return _unique_match(folder_name, wanted, _candidate_folders(folder_name, roots))
    preferred = _browser_last_directories() + _recent_candidates()
    found = _unique_match(folder_name, wanted, preferred)
    if found is not None:
        return found
    return _unique_match(folder_name, wanted, _candidate_folders(folder_name, _likely_parents()))


def _unique_match(name: str, wanted: list[tuple[str, int | None]], candidates: list[Path]) -> Path | None:
    matches: list[Path] = []
    seen: set[str] = set()
    for candidate in candidates:
        matched = _matching_folder(candidate, name, wanted)
        if matched is None:
            continue
        key = str(matched)
        if key in seen:
            continue
        seen.add(key)
        matches.append(matched)
    if len(matches) == 1:
        return matches[0]
    return None


def _matching_folder(candidate: Path, name: str, wanted: list[tuple[str, int | None]]) -> Path | None:
    folder = Path(candidate)
    if folder.name == name and _folder_matches(folder, wanted):
        return folder.resolve()
    child = folder / name
    if child.name == name and _folder_matches(child, wanted):
        return child.resolve()
    return None


def _relative_reports(name: str, files: list[dict[str, object]]) -> list[tuple[str, int | None]]:
    wanted: list[tuple[str, int | None]] = []
    prefix = name.strip() + "/"
    for item in files or []:
        if not isinstance(item, dict):
            continue
        path = str(item.get("path") or "").replace("\\", "/")
        if path.startswith(prefix):
            path = path[len(prefix):]
        if not path or path.startswith("../"):
            continue
        size = item.get("size")
        wanted.append((path, int(size) if isinstance(size, int) else None))
    return wanted


def _candidate_folders(name: str, roots: list[Path]) -> list[Path]:
    candidates: list[Path] = []
    for root in roots:
        base = Path(root)
        candidates.append(base)
        candidates.append(base / name)
        try:
            children = list(base.iterdir()) if base.is_dir() else []
        except OSError:
            children = []
        for child in children:
            if child.is_dir() and not child.name.startswith("."):
                candidates.append(child)
                candidates.append(child / name)
    unique: list[Path] = []
    seen: set[str] = set()
    for candidate in candidates:
        key = str(candidate)
        if key in seen:
            continue
        seen.add(key)
        unique.append(candidate)
    return unique


def _likely_parents() -> list[Path]:
    home = Path.home()
    parents = [Path.cwd(), home, home / "Desktop", home / "Documents", home / "Downloads"]
    return parents


def _browser_last_directories() -> list[Path]:
    """Read the last folder chosen in Edge or Chrome, including file:// pages."""
    home = Path.home()
    local = Path(os.environ.get("LOCALAPPDATA") or home / "AppData" / "Local")
    roots = [
        local / "Microsoft" / "Edge" / "User Data",
        local / "Google" / "Chrome" / "User Data",
        home / ".config" / "microsoft-edge",
        home / ".config" / "google-chrome",
    ]
    found: list[Path] = []
    for root in roots:
        if not root.is_dir():
            continue
        for prefs in root.glob("*/Preferences"):
            directory = _preference_directory(prefs)
            if directory is not None:
                found.append(directory)
    return found


def _recent_candidates() -> list[Path]:
    """Return folders named by recent Windows shortcuts, without PowerShell."""
    if sys.platform != "win32":
        return []
    recent = Path.home() / "AppData" / "Roaming" / "Microsoft" / "Windows" / "Recent"
    if not recent.is_dir():
        return []
    try:
        links = sorted(recent.glob("*.lnk"), key=lambda item: item.stat().st_mtime, reverse=True)
    except OSError:
        return []
    found: list[Path] = []
    for link in links[:60]:
        target = _shortcut_target(link)
        if target is None:
            continue
        path = target if target.is_dir() else target.parent
        for _ in range(6):
            found.append(path)
            if path.parent == path:
                break
            path = path.parent
    return found


def _shortcut_target(link: Path) -> Path | None:
    """Read the local target path from a .lnk file."""
    try:
        data = link.read_bytes()
    except OSError:
        return None
    if len(data) < 0x4C or data[0:4] != b"\x4c\x00\x00\x00":
        return None
    flags = int.from_bytes(data[0x14:0x18], "little")
    offset = 0x4C
    if flags & 0x01:
        if offset + 2 > len(data):
            return None
        offset += 2 + int.from_bytes(data[offset:offset + 2], "little")
    if not flags & 0x02 or offset + 0x1C > len(data):
        return None
    info = data[offset:]
    header_size = int.from_bytes(info[4:8], "little")
    info_flags = int.from_bytes(info[8:12], "little")
    if not info_flags & 0x01:
        return None
    path_offset = int.from_bytes(info[16:20], "little")
    raw = b""
    if header_size >= 0x24 and len(info) >= 0x20:
        unicode_offset = int.from_bytes(info[28:32], "little")
        if unicode_offset:
            raw = info[unicode_offset:]
            end = 0
            while end + 1 < len(raw) and raw[end:end + 2] != b"\x00\x00":
                end += 2
            text = raw[:end].decode("utf-16-le", "replace").strip()
            return Path(text) if text else None
    raw = info[path_offset:]
    encoded = raw.split(b"\x00", 1)[0]
    try:
        text = encoded.decode("mbcs" if sys.platform == "win32" else "utf-8", "replace").strip()
    except LookupError:
        text = encoded.decode("utf-8", "replace").strip()
    return Path(text) if text else None


def _preference_directory(prefs: Path) -> Path | None:
    try:
        payload = json.loads(prefs.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    selectfile = payload.get("selectfile") if isinstance(payload, dict) else None
    if not isinstance(selectfile, dict):
        return None
    directory = selectfile.get("last_directory")
    if not isinstance(directory, str) or not directory.strip():
        return None
    return Path(directory)


def _folder_matches(folder: Path, wanted: list[tuple[str, int | None]]) -> bool:
    for relative, size in wanted:
        candidate = folder / relative
        if not candidate.is_file():
            return False
        if size is not None and candidate.stat().st_size != size:
            return False
    return True


def run_folder(root: Path, run_id: str) -> Path:
    """Resolve one run folder inside the chosen evidence folder."""
    if not isinstance(run_id, str) or not run_id.strip():
        raise ValueError("Run id is missing")
    if "/" in run_id or "\\" in run_id or run_id in {".", ".."}:
        raise ValueError("Run id is not a folder name")
    folder = Path(root).resolve()
    target = (folder / run_id).resolve()
    try:
        target.relative_to(folder)
    except ValueError as exc:
        raise ValueError("Run folder is outside the evidence folder") from exc
    if not target.is_dir():
        raise FileNotFoundError(str(target))
    return target


def open_run_folder(root: Path, run_id: str, opener=None) -> Path:
    target = run_folder(root, run_id)
    launch = open_in_file_manager if opener is None else opener
    launch(target)
    return target


def open_in_file_manager(path: Path) -> None:
    """Open a folder in Windows File Explorer, or the desktop file manager."""
    if sys.platform == "win32":
        os.startfile(str(path))
        return
    subprocess.Popen(["xdg-open", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def pick_evidence_folder() -> Path | None:
    """Ask the desktop for an evidence folder and return its absolute path."""
    if sys.platform == "win32":
        command = [
            "powershell",
            "-NoProfile",
            "-Command",
            (
                "Add-Type -AssemblyName System.Windows.Forms; "
                "$owner = New-Object System.Windows.Forms.Form; "
                "$owner.TopMost = $true; "
                "$owner.ShowInTaskbar = $false; "
                "$dialog = New-Object System.Windows.Forms.FolderBrowserDialog; "
                "$dialog.Description = 'Choose evidence folder'; "
                "if ($dialog.ShowDialog($owner) -eq 'OK') { $dialog.SelectedPath }; "
                "$owner.Dispose()"
            ),
        ]
        completed = subprocess.run(command, capture_output=True, text=True, check=False)
        chosen = (completed.stdout or "").strip()
        if completed.returncode != 0:
            raise RuntimeError("The folder dialog could not be opened")
        return Path(chosen) if chosen else None
    for command in (
        ["zenity", "--file-selection", "--directory", "--title=Choose evidence folder"],
        ["kdialog", "--getexistingdirectory", str(Path.home())],
    ):
        try:
            completed = subprocess.run(command, capture_output=True, text=True, check=False)
        except OSError:
            continue
        chosen = (completed.stdout or "").strip()
        if completed.returncode == 0 and chosen:
            return Path(chosen)
        if completed.returncode != 0:
            return None
    raise RuntimeError("No folder dialog is available")


def _helper_is_current(port: int) -> bool:
    from urllib.request import urlopen

    try:
        with urlopen(f"http://{HELPER_HOST}:{port}/build", timeout=0.5) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (OSError, ValueError, json.JSONDecodeError):
        return False
    current = installed_build()
    return payload.get("version") == current.get("version") and payload.get("revision") == current.get("revision")


def _stop_helper(port: int) -> None:
    """Stop a helper on this port when it is an older pytest-junit-viewer helper."""
    import os
    import signal

    for pid in _listener_pids(port):
        if not _is_helper_process(pid):
            continue
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            continue


def _listener_pids(port: int) -> list[int]:
    import os
    import subprocess

    if sys.platform == "win32":
        completed = subprocess.run(["netstat", "-ano", "-p", "tcp"], capture_output=True, text=True, check=False)
        pids = []
        needle = f":{port}"
        for line in (completed.stdout or "").splitlines():
            if needle not in line or "LISTENING" not in line.upper():
                continue
            parts = line.split()
            if parts and parts[-1].isdigit():
                pids.append(int(parts[-1]))
        return pids
    pids = []
    for name in os.listdir("/proc"):
        if not name.isdigit():
            continue
        try:
            cmdline = Path(f"/proc/{name}/cmdline").read_bytes().replace(b"\x00", b" ").decode("utf-8", "replace")
        except OSError:
            continue
        if "pytest_junit_viewer.helper" in cmdline and f"--port {port}" in cmdline:
            pids.append(int(name))
        elif "pytest_junit_viewer.helper" in cmdline and port == HELPER_PORT and "--port" not in cmdline:
            pids.append(int(name))
    return pids


def _is_helper_process(pid: int) -> bool:
    import subprocess

    if sys.platform == "win32":
        completed = subprocess.run(
            ["powershell", "-NoProfile", "-Command", f"(Get-CimInstance Win32_Process -Filter \"ProcessId={pid}\").CommandLine"],
            capture_output=True,
            text=True,
            check=False,
        )
        return "pytest_junit_viewer.helper" in (completed.stdout or "")
    try:
        cmdline = Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\x00", b" ").decode("utf-8", "replace")
    except OSError:
        return False
    return "pytest_junit_viewer.helper" in cmdline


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
    if _accepts(url) and _helper_is_current(port):
        return None
    if _accepts(url):
        _stop_helper(port)
        for _ in range(50):
            if not _accepts(url):
                break
            time.sleep(0.05)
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
    chosen = {"root": None}

    class Handler(BaseHTTPRequestHandler):
        def do_OPTIONS(self) -> None:
            self._send(204, b"", "text/plain; charset=utf-8")

        def do_GET(self) -> None:
            path = urlparse(self.path).path
            if path == "/build":
                body = json.dumps(installed_build()).encode("utf-8")
                self._send(200, body, "application/json; charset=utf-8")
                return
            if path == "/choose-folder":
                self._send(200, b'{"ok": true}', "application/json; charset=utf-8")
                return
            if path != "/view":
                self._send(404, b"not found", "text/plain; charset=utf-8")
                return
            body = json.dumps(load_view(target)).encode("utf-8")
            self._send(200, body, "application/json; charset=utf-8")

        def do_POST(self) -> None:
            route = urlparse(self.path).path
            if route == "/choose-folder":
                try:
                    payload = self._json()
                except ValueError as exc:
                    self._send(400, str(exc).encode("utf-8"), "text/plain; charset=utf-8")
                    return
                try:
                    root = Path(payload["path"]) if payload.get("path") else pick_evidence_folder()
                    if root is None:
                        self._send(200, json.dumps({"cancelled": True}).encode("utf-8"), "application/json; charset=utf-8")
                        return
                    body = evidence_payload(root)
                except (OSError, RuntimeError, ValueError) as exc:
                    self._send(400, str(exc).encode("utf-8"), "text/plain; charset=utf-8")
                    return
                chosen["root"] = Path(str(body["path"]))
                self._send(200, json.dumps(body).encode("utf-8"), "application/json; charset=utf-8")
                return
            if route == "/confirm-folder":
                try:
                    payload = self._json()
                except ValueError as exc:
                    self._send(400, str(exc).encode("utf-8"), "text/plain; charset=utf-8")
                    return
                files = payload.get("files") if isinstance(payload.get("files"), list) else []
                name = str(payload.get("name") or "")
                try:
                    root = Path(payload["path"]) if payload.get("path") else pick_evidence_folder()
                except (OSError, RuntimeError) as exc:
                    self._send(400, str(exc).encode("utf-8"), "text/plain; charset=utf-8")
                    return
                if root is None:
                    self._send(200, json.dumps({"cancelled": True}).encode("utf-8"), "application/json; charset=utf-8")
                    return
                if not evidence_matches(root, name, files):
                    self._send(400, b"That folder is not the loaded evidence folder", "text/plain; charset=utf-8")
                    return
                chosen["root"] = Path(root).resolve()
                self._send(200, json.dumps({"path": str(chosen["root"])}).encode("utf-8"), "application/json; charset=utf-8")
                return
            if route == "/locate-folder":
                try:
                    payload = self._json()
                except ValueError as exc:
                    self._send(400, str(exc).encode("utf-8"), "text/plain; charset=utf-8")
                    return
                files = payload.get("files") if isinstance(payload.get("files"), list) else []
                found = locate_evidence_folder(str(payload.get("name") or ""), files)
                if found is None:
                    self._send(404, b"Evidence folder path was not found", "text/plain; charset=utf-8")
                    return
                chosen["root"] = found
                self._send(200, json.dumps({"path": str(found)}).encode("utf-8"), "application/json; charset=utf-8")
                return
            if route == "/open-folder":
                try:
                    payload = self._json()
                except ValueError as exc:
                    self._send(400, str(exc).encode("utf-8"), "text/plain; charset=utf-8")
                    return
                root = chosen["root"]
                if payload.get("path"):
                    root = Path(str(payload.get("path")))
                if root is None:
                    self._send(409, b"Choose the evidence folder first", "text/plain; charset=utf-8")
                    return
                try:
                    opened = open_run_folder(root, str(payload.get("run") or ""))
                except (OSError, ValueError) as exc:
                    self._send(400, str(exc).encode("utf-8"), "text/plain; charset=utf-8")
                    return
                chosen["root"] = Path(root).resolve()
                self._send(200, json.dumps({"path": str(opened)}).encode("utf-8"), "application/json; charset=utf-8")
                return
            if route != "/view":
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
