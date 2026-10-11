"""
Clean all Python tooling caches from the project: __pycache__/ directories,
.pyc/.pyo files, .pytest_cache/, and .ruff_cache/.

This script recursively removes them to keep the project clean. It never
descends into .venv/, node_modules/, .git/, or frontend/.angular/ — those are
either vendored dependencies or a different toolchain's own cache.

Usage:
    uv run python .scripts/clean_pycache.py

Note: Close your IDE/editor and stop any running Python processes first
      to avoid "Access Denied" errors on Windows.
"""

import os
import shutil
import sys
import time
from pathlib import Path

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

CACHE_DIR_NAMES = {"__pycache__", ".pytest_cache", ".ruff_cache"}
CACHE_FILE_SUFFIXES = (".pyc", ".pyo")
SKIP_DIR_NAMES = {".venv", "node_modules", ".git", ".angular"}


def clean_caches(root_dir: Path) -> tuple[int, int]:
    dirs_removed = 0
    files_removed = 0

    print(f"🧹 Cleaning Python tooling caches from: {root_dir}")
    print("=" * 60)

    cache_dirs = []
    for root, dirs, _files in os.walk(root_dir):
        dirs[:] = [d for d in dirs if d not in SKIP_DIR_NAMES]
        for dir_name in list(dirs):
            if dir_name in CACHE_DIR_NAMES:
                cache_dirs.append(Path(root) / dir_name)
                dirs.remove(dir_name)  # don't walk into it, we're deleting it whole

    # Remove each cache directory with all its contents
    for dir_path in cache_dirs:
        try:
            if dir_path.exists():
                # Try to remove with retry logic for Windows file locking
                max_retries = 3
                for attempt in range(max_retries):
                    try:
                        shutil.rmtree(dir_path)
                        print(f"✅ Removed directory: {dir_path.relative_to(root_dir)}")
                        dirs_removed += 1
                        break
                    except PermissionError:
                        if attempt < max_retries - 1:
                            time.sleep(0.1)  # Wait a bit and retry
                        else:
                            raise
        except PermissionError:
            print(f"⚠️  Skipped (in use): {dir_path.relative_to(root_dir)}")
        except Exception as e:
            print(f"❌ Error removing {dir_path}: {e}")

    # Also remove any standalone .pyc and .pyo files
    for root, dirs, files in os.walk(root_dir):
        dirs[:] = [d for d in dirs if d not in SKIP_DIR_NAMES]
        for file_name in files:
            if file_name.endswith(CACHE_FILE_SUFFIXES):
                file_path = Path(root) / file_name
                try:
                    file_path.unlink()
                    print(f"✅ Removed file: {file_path.relative_to(root_dir)}")
                    files_removed += 1
                except Exception as e:
                    print(f"❌ Error removing {file_path}: {e}")

    return dirs_removed, files_removed


def main():
    # .scripts/ lives directly under the repo root
    root_path = Path(__file__).resolve().parent.parent
    print("🚀 Python Cache Cleaner")
    print()

    dirs_removed, files_removed = clean_caches(root_path)

    print()
    print("=" * 60)
    print("✅ Cleanup Complete!")
    print("📊 Summary:")
    print(f"   - Directories removed: {dirs_removed}")
    print(f"   - Files removed: {files_removed}")
    print(f"   - Total items cleaned: {dirs_removed + files_removed}")

    if dirs_removed == 0 and files_removed == 0:
        print()
        print("💡 No cache files found. Project is already clean!")

    # Check if any targeted cache directories are still left standing
    remaining = []
    for root, dirs, _files in os.walk(root_path):
        dirs[:] = [d for d in dirs if d not in SKIP_DIR_NAMES]
        for dir_name in dirs:
            if dir_name in CACHE_DIR_NAMES:
                remaining.append(Path(root) / dir_name)

    if remaining:
        print()
        print("⚠️  Warning: Some cache directories could not be removed:")
        for path in remaining:
            print(f"   - {path.relative_to(root_path)}")
        print()
        print("💡 These directories are likely in use by:")
        print("   - Running Python processes (stop your app)")
        print("   - VS Code / IDE (close your editor)")
        print("   - Windows file explorer (close the folder)")
        print()
        print("   Close these and run the script again.")


if __name__ == "__main__":
    main()
