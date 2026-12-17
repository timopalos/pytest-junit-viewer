"""Identity of the installed package, not of a JUnit report.

The page shows this so a reinstall of a newer build changes the number at
the top. Suite properties such as BUILD_ID are left in the property tables.
"""

from __future__ import annotations

import json
import subprocess
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path

from pytest_junit_viewer import __version__


def package_version() -> str:
    return __version__


def package_revision() -> str | None:
    """Git commit from the installed distribution, or from a local checkout."""
    commit = _direct_url_commit()
    if commit:
        return commit[:12]
    return _git_commit()


def installed_build() -> dict[str, str | None]:
    version = package_version()
    revision = package_revision()
    label = version if not revision else f"{version} ({revision})"
    return {"version": version, "revision": revision, "label": label}


def _direct_url_commit() -> str | None:
    try:
        dist = distribution("pytest-junit-viewer")
    except PackageNotFoundError:
        return None
    text = dist.read_text("direct_url.json")
    if not text:
        return None
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        return None
    vcs = payload.get("vcs_info")
    if not isinstance(vcs, dict):
        return None
    commit = vcs.get("commit_id")
    if isinstance(commit, str) and commit.strip():
        return commit.strip()
    return None


def _git_commit() -> str | None:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if not (parent / ".git").exists():
            continue
        try:
            result = subprocess.run(
                ["git", "-C", str(parent), "rev-parse", "--short", "HEAD"],
                capture_output=True,
                text=True,
                check=False,
                timeout=2,
            )
        except (OSError, subprocess.TimeoutExpired):
            return None
        if result.returncode != 0:
            return None
        sha = result.stdout.strip()
        return sha or None
    return None
