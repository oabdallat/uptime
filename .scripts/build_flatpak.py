"""Builds the Linux Flatpak: Angular build, staged sources, flatpak-builder, then a single-file bundle.

    uv run python .scripts/build_flatpak.py [--install]

Needs once: flatpak install --user flathub org.flatpak.Builder org.kde.Platform//6.11 org.kde.Sdk//6.11 \
            io.qt.PySide.BaseApp//6.11
"""

import datetime
import json
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
FLATPAK_DIR = ROOT / ".scripts" / "flatpak"
BUILD = ROOT / ".build" / "flatpak"
STAGE = BUILD / "src"
APP_ID = "io.github.oabdallat.Uptime"

sys.path.insert(0, str(FLATPAK_DIR))
from python_sources import build_module  # noqa: E402


def _run(command: list[str], cwd: Path = ROOT) -> None:
    print("+", " ".join(command), flush=True)
    subprocess.run(command, cwd=cwd, check=True)


def _stage() -> None:
    version = json.loads((ROOT / "version.json").read_text(encoding="utf-8"))["version"]
    shutil.rmtree(STAGE, ignore_errors=True)
    backend = STAGE / "backend"
    skip = shutil.ignore_patterns("__pycache__", "*.pyc")
    for name in ("src", "alembic", "assets"):
        shutil.copytree(ROOT / "backend" / name, backend / name, ignore=skip)
    for name in ("configurations.json", "desktop_main.py"):
        shutil.copy2(ROOT / "backend" / name, backend / name)
    shutil.copytree(ROOT / ".build" / "frontend" / "browser", STAGE / "frontend_dist")
    for name in (f"{APP_ID}.yml", f"{APP_ID}.desktop", "uptime.sh"):
        shutil.copy2(FLATPAK_DIR / name, STAGE / name)
    metainfo = (FLATPAK_DIR / f"{APP_ID}.metainfo.xml").read_text(encoding="utf-8")
    metainfo = metainfo.replace("@VERSION@", version).replace("@DATE@", datetime.date.today().isoformat())
    (STAGE / f"{APP_ID}.metainfo.xml").write_text(metainfo, encoding="utf-8")
    shutil.copy2(ROOT / "LICENSE", STAGE / "LICENSE")
    icon = Image.open(ROOT / "backend" / "assets" / "icon.ico").convert("RGBA")
    icon.resize((256, 256), Image.Resampling.LANCZOS).save(STAGE / "icon.png")
    (STAGE / "python-deps.json").write_text(json.dumps(build_module(), indent=2), encoding="utf-8")


def main() -> None:
    _run(["npm", "ci"], ROOT / "frontend")
    _run(["npx", "ng", "build", "--output-path", str(ROOT / ".build" / "frontend")], ROOT / "frontend")
    _stage()
    builder = ["flatpak", "run", "--user", "org.flatpak.Builder"]
    command = [*builder, "--force-clean", "--user", f"--state-dir={BUILD / 'state'}", f"--repo={BUILD / 'repo'}"]
    if "--install" in sys.argv[1:]:
        command.append("--install")
    _run([*command, str(BUILD / "app"), str(STAGE / f"{APP_ID}.yml")])
    bundle = ROOT / ".build" / "dist" / "Uptime.flatpak"
    bundle.parent.mkdir(parents=True, exist_ok=True)
    _run(["flatpak", "build-bundle", str(BUILD / "repo"), str(bundle), APP_ID,
          "--runtime-repo=https://dl.flathub.org/repo/flathub.flatpakrepo"])
    print(f"Bundle: {bundle}")


if __name__ == "__main__":
    main()
