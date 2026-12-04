#!/usr/bin/env python3
"""Single source of truth for the app version: ``version.json`` at the repo
root. Run this after bumping it there — it propagates the version into every
other file that needs it, so you never hand-edit more than one place.

Usage:
    uv run python .scripts/sync_version.py
"""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION_FILE = ROOT / "version.json"
PYPROJECT_FILE = ROOT / "pyproject.toml"
CONFIGURATIONS_FILE = ROOT / "backend" / "configurations.json"
PACKAGE_JSON_FILE = ROOT / "frontend" / "package.json"
INSTALLER_TEMPLATES_DIR = ROOT / ".scripts" / "templates" / "installer"
BUILD_DIR = ROOT / ".build"
INSTALLER_DIR = BUILD_DIR / "installer"
VERSION_PLACEHOLDER = "__APP_VERSION__"


def _read_version() -> str:
    data = json.loads(VERSION_FILE.read_text(encoding="utf-8"))
    version = data.get("version")
    if not version or not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError(
            f"version.json 'version' must be X.Y.Z (got {version!r})"
        )
    return version


def _update_pyproject(version: str) -> str:
    text = PYPROJECT_FILE.read_text(encoding="utf-8")
    new_text, count = re.subn(
        r'^version = "[^"]*"$', f'version = "{version}"', text, count=1, flags=re.MULTILINE
    )
    if count == 0:
        raise ValueError(f"No 'version = \"...\"' line found in {PYPROJECT_FILE}")
    if new_text == text:
        return "already up to date"
    PYPROJECT_FILE.write_text(new_text, encoding="utf-8")
    return "updated"


def _update_configurations(version: str) -> str:
    data = json.loads(CONFIGURATIONS_FILE.read_text(encoding="utf-8"))
    if data.get("app", {}).get("version") == version:
        return "already up to date"
    data.setdefault("app", {})["version"] = version
    CONFIGURATIONS_FILE.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return "updated"


def _update_package_json(version: str) -> str:
    if not PACKAGE_JSON_FILE.exists():
        return "skipped (not found)"
    data = json.loads(PACKAGE_JSON_FILE.read_text(encoding="utf-8"))
    if data.get("version") == version:
        return "already up to date"
    data["version"] = version
    PACKAGE_JSON_FILE.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return "updated"


def _generate_installers(version: str) -> dict[str, str]:
    if not INSTALLER_TEMPLATES_DIR.exists():
        return {}

    INSTALLER_DIR.mkdir(parents=True, exist_ok=True)

    results: dict[str, str] = {}
    for template_file in sorted(INSTALLER_TEMPLATES_DIR.glob("*.template")):
        text = template_file.read_text(encoding="utf-8")
        if VERSION_PLACEHOLDER not in text:
            raise ValueError(f"No '{VERSION_PLACEHOLDER}' placeholder found in {template_file}")
        rendered = text.replace(VERSION_PLACEHOLDER, version)

        output_file = INSTALLER_DIR / template_file.stem
        label = f".build/installer/{output_file.name}"
        if output_file.exists() and output_file.read_text(encoding="utf-8") == rendered:
            results[label] = "already up to date"
        else:
            output_file.write_text(rendered, encoding="utf-8")
            results[label] = "generated"
    return results


def _run(command: list[str], cwd: Path) -> None:
    # which() resolves npm to npm.cmd on Windows.
    executable = shutil.which(command[0])
    if executable is None:
        raise FileNotFoundError(f"{command[0]} not found on PATH; lock files are not synced")
    subprocess.run([executable, *command[1:]], cwd=cwd, check=True)


def _update_lock_files() -> None:
    _run(["uv", "lock"], ROOT)
    _run(["npm", "install", "--package-lock-only", "--ignore-scripts"], ROOT / "frontend")


def main() -> None:
    version = _read_version()

    updates = {
        "pyproject.toml": _update_pyproject(version),
        "backend/configurations.json": _update_configurations(version),
        "frontend/package.json": _update_package_json(version),
        **_generate_installers(version),
    }

    print(f"Version: {version}")
    for name, status in updates.items():
        print(f"  {status:<20} {name}")

    print("Syncing lock files...", flush=True)
    _update_lock_files()


if __name__ == "__main__":
    sys.exit(main())
