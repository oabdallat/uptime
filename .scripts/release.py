"""Tag the current commit with the version in version.json and push the tag.

Pushing the tag starts the Release workflow, which builds the installer and publishes the
GitHub release. Run from anywhere: `uv run python .scripts/release.py`.
"""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def git(*args: str) -> str:
    result = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    if result.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout.strip()


def main() -> None:
    version = json.loads((ROOT / "version.json").read_text(encoding="utf-8"))["version"]
    tag = f"v{version}"

    if git("status", "--porcelain"):
        sys.exit("Working tree has uncommitted changes. Commit or stash them first.")
    branch = git("rev-parse", "--abbrev-ref", "HEAD")
    if branch != "main":
        sys.exit(f"On '{branch}', not 'main'. Merge the version bump and check out main first.")

    git("fetch", "origin", "main", "--tags")
    if git("rev-parse", "HEAD") != git("rev-parse", "origin/main"):
        sys.exit("Local main differs from origin/main. Pull (or push) first.")
    if git("tag", "--list", tag) or git("ls-remote", "--tags", "origin", tag):
        sys.exit(f"Tag {tag} already exists.")

    # Push the ref directly: no local tag is left behind if the push fails.
    git("push", "origin", f"HEAD:refs/tags/{tag}")
    print(f"Pushed {tag}. Watch the Release run in the Actions tab.")


if __name__ == "__main__":
    main()
