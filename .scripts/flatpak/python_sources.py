"""Turns uv.lock into a flatpak-builder module: every Python dependency pinned by URL and SHA-256."""

import json
import subprocess
import tomllib
from pathlib import Path

from packaging.markers import Marker
from packaging.requirements import Requirement
from packaging.tags import Tag
from packaging.utils import canonicalize_name, parse_wheel_filename

ROOT = Path(__file__).resolve().parents[2]
PYTHON = (3, 13)  # org.kde.Platform 6.11
ARCHES = ("x86_64", "aarch64")
FROM_BASE_APP = {"pyside6", "pyside6-addons", "pyside6-essentials", "pyside6-pdf", "pyside6-webengine", "shiboken6"}
_ENVIRONMENT = {"sys_platform": "linux", "platform_system": "Linux", "os_name": "posix", "python_version": "3.13",
                "python_full_version": "3.13.0", "platform_python_implementation": "CPython",
                "implementation_name": "cpython"}


def _wanted() -> list[str]:
    """Names of the runtime and desktop-shell dependencies that apply to Linux."""
    exported = subprocess.run(
        ["uv", "export", "--frozen", "--no-dev", "--group", "desktop", "--no-emit-project", "--no-hashes",
         "--no-annotate", "--no-header"],
        cwd=ROOT, check=True, capture_output=True, text=True,
    ).stdout
    names = []
    for line in exported.splitlines():
        requirement = Requirement(line)
        applies = requirement.marker is None or any(
            Marker(str(requirement.marker)).evaluate({**_ENVIRONMENT, "platform_machine": arch}) for arch in ARCHES
        )
        if applies and canonicalize_name(requirement.name) not in FROM_BASE_APP:
            names.append(canonicalize_name(requirement.name))
    return names


def _fits(tag: Tag, arch: str) -> bool:
    minor = PYTHON[1]
    pure = tag.interpreter in ("py3", f"py3{minor}") and tag.abi == "none"
    native = (tag.interpreter == f"cp3{minor}" and tag.abi in (f"cp3{minor}", "abi3", "none")) or (
        tag.abi == "abi3" and tag.interpreter.startswith("cp3") and int(tag.interpreter[3:]) <= minor
    )
    platform = tag.platform == "any" or (tag.platform.startswith("manylinux") and tag.platform.endswith(arch))
    return (pure or native or (tag.interpreter == "py3" and tag.abi == "none")) and platform


def _source(file: dict, arch: str | None = None) -> dict:
    source = {"type": "file", "url": file["url"], "sha256": file["hash"].removeprefix("sha256:")}
    if arch:
        source["only-arches"] = [arch]
    return source


def build_module() -> dict:
    lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    packages = {canonicalize_name(p["name"]): p for p in lock["package"]}
    sources, requirements = [], []
    for name in _wanted():
        package = packages[name]
        picked: dict[str, dict] = {}
        for arch in ARCHES:
            for wheel in package.get("wheels", []):
                tags = parse_wheel_filename(wheel["url"].rsplit("/", 1)[1])[3]
                if any(_fits(tag, arch) for tag in tags):
                    picked[arch] = wheel
                    break
        if not package.get("wheels"):  # pure-Python projects that only publish a source archive
            sources.append(_source(package["sdist"]))
            requirements.append(f"{name}=={package['version']}")
            continue
        if len(picked) != len(ARCHES):
            raise SystemExit(f"No wheel for {name} {package['version']} on {sorted(set(ARCHES) - set(picked))}")
        if picked["x86_64"] == picked["aarch64"]:
            sources.append(_source(picked["x86_64"]))
        else:
            sources.extend(_source(picked[arch], arch) for arch in ARCHES)
        requirements.append(f"{name}=={package['version']}")
    install = "pip3 install --no-index --no-deps --no-build-isolation --ignore-installed --find-links=. --prefix=${FLATPAK_DEST} "
    return {"name": "python-deps", "buildsystem": "simple",
            "build-commands": [install + " ".join(requirements)], "sources": sources}


if __name__ == "__main__":
    print(json.dumps(build_module(), indent=2))
