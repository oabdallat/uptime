# PyInstaller spec for the packaged desktop build.
#
# Run via `.scripts/build_desktop.py`, which builds the Angular app into
# .build/frontend/browser first — this spec assumes that directory already
# exists. The bundle's internal "frontend_dist" folder name (below) is a
# runtime contract with src/application/common/constants/path.py; it has
# nothing to do with where the Angular build lives on disk pre-packaging.
#
#   uv run pyinstaller .scripts/desktop.spec --distpath .build/dist --workpath .build/pyinstaller --noconfirm

from pathlib import Path

ROOT_DIR = Path(".").resolve()
BACKEND_DIR = ROOT_DIR / "backend"
FRONTEND_BUILD_DIR = ROOT_DIR / ".build" / "frontend" / "browser"

datas = [
    (str(BACKEND_DIR / "configurations.json"), "."),
    # Applied at startup and on restore; src/application/common/constants/path.py (ALEMBIC_DIR).
    (str(BACKEND_DIR / "alembic" / "versions"), "alembic/versions"),
    (str(BACKEND_DIR / "alembic" / "env.py"), "alembic"),
    (str(BACKEND_DIR / "assets" / "icon.ico"), "assets"),
    (str(BACKEND_DIR / "src" / "i18n" / "locales"), "src/i18n/locales"),
    (str(BACKEND_DIR / "src" / "infrastructure" / "templates"), "src/infrastructure/templates"),
    (str(FRONTEND_BUILD_DIR), "frontend_dist"),
]

hiddenimports = [
    # uvicorn resolves its event loop / HTTP protocol implementation by
    # dynamic import at runtime ("auto"), which static analysis misses.
    "uvicorn.logging",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan",
    "uvicorn.lifespan.on",
    # SQLAlchemy's sqlite+aiosqlite dialect resolves the aiosqlite DBAPI via
    # a dynamic import_dbapi() call, which static analysis misses.
    "aiosqlite",
    # alembic/env.py is bundled as a data file, so PyInstaller never sees what it imports. Without
    # this a fresh database can't be migrated (ModuleNotFoundError) and the app can't start.
    "src.infrastructure.database.init_db",
]

a = Analysis(
    [str(BACKEND_DIR / "desktop_main.py")],
    pathex=[str(BACKEND_DIR)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Uptime",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=str(BACKEND_DIR / "assets" / "icon.ico"),
)

# One-dir, not one-file: nothing is unpacked to %TEMP% on each launch, so the app starts faster
# and runs as a single process. Output: <distpath>/Uptime/Uptime.exe plus its _internal folder.
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="Uptime",
)
