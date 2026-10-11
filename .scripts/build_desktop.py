#!/usr/bin/env python3
"""One-shot build of the packaged Windows desktop app.

Bump the version in version.json first, then run:
    uv run python .scripts/build_desktop.py

Pipeline: sync_version.py -> `ng build` -> PyInstaller -> Inno Setup
(ISCC.exe, if found on PATH) + NSIS (makensis.exe, if found on PATH).

Every artifact this pipeline produces lands under the single gitignored
.build/ directory at the repo root (see CLAUDE.md's Project Layout section)
— nothing is written into backend/ or frontend/ anymore. Each step's own
output subdirectory is cleaned before it runs so stale files from a
previous version never leak into the new build.

PyInstaller is an optional dependency (the "desktop" extra in pyproject.toml,
not installed by a plain `uv sync`) — this script always invokes it via
`uv run --extra desktop`, which pulls it in on demand.
"""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT / "backend"
FRONTEND_DIR = ROOT / "frontend"
BUILD_DIR = ROOT / ".build"
FRONTEND_BUILD_DIR = BUILD_DIR / "frontend"
PYINSTALLER_WORK_DIR = BUILD_DIR / "pyinstaller"
DIST_DIR = BUILD_DIR / "dist"
SPEC_FILE = ROOT / ".scripts" / "desktop.spec"
INNO_SETUP_FILE = BUILD_DIR / "installer" / "uptime.iss"
NSIS_FILE = BUILD_DIR / "installer" / "uptime.nsi"


def _run(command: list[str], cwd: Path) -> None:
    resolved = shutil.which(command[0]) or command[0]
    print(f"$ {' '.join(command)}  (cwd={cwd})")
    subprocess.run([resolved, *command[1:]], cwd=cwd, check=True)


def _sync_version() -> None:
    _run([sys.executable, str(ROOT / ".scripts" / "sync_version.py")], cwd=ROOT)


def _build_frontend() -> None:
    if FRONTEND_BUILD_DIR.exists():
        shutil.rmtree(FRONTEND_BUILD_DIR)
    _run(
        ["npx", "ng", "build", "--base-href", "./", "--output-path", str(FRONTEND_BUILD_DIR)],
        cwd=FRONTEND_DIR,
    )

    if not (FRONTEND_BUILD_DIR / "browser").exists():
        raise RuntimeError(f"Expected Angular output at {FRONTEND_BUILD_DIR / 'browser'}, not found")


def _build_backend_exe() -> None:
    for stale_dir in (DIST_DIR, PYINSTALLER_WORK_DIR):
        if stale_dir.exists():
            shutil.rmtree(stale_dir)
    _run(
        [
            "uv",
            "run",
            "--extra",
            "desktop",
            "pyinstaller",
            str(SPEC_FILE),
            "--distpath",
            str(DIST_DIR),
            "--workpath",
            str(PYINSTALLER_WORK_DIR),
            "--noconfirm",
        ],
        cwd=ROOT,
    )


def _build_inno_installer() -> None:
    iscc = shutil.which("ISCC") or shutil.which("ISCC.exe")
    if not iscc:
        print("ISCC.exe not found on PATH — skipping Inno Setup installer.")
        print(f"Install Inno Setup, then run: ISCC {INNO_SETUP_FILE}")
        return
    _run([iscc, str(INNO_SETUP_FILE)], cwd=ROOT)


def _build_nsis_installer() -> None:
    makensis = shutil.which("makensis") or shutil.which("makensis.exe")
    if not makensis:
        print("makensis.exe not found on PATH — skipping NSIS installer.")
        print(f"Install NSIS, then run: makensis {NSIS_FILE}")
        return
    _run([makensis, str(NSIS_FILE)], cwd=ROOT)


def main() -> None:
    _sync_version()
    _build_frontend()
    _build_backend_exe()
    _build_inno_installer()
    _build_nsis_installer()
    print("Build complete.")


if __name__ == "__main__":
    main()
