"""One running copy per user: the first one listens on a Unix socket, later ones ask it to show itself."""

import fcntl
import os
import socket
import tempfile
import threading
from collections.abc import Callable
from pathlib import Path
from typing import IO
import sys

assert sys.platform != "win32"  # Linux only; also tells the type checker on Windows

def runtime_dir() -> Path:
    base = Path(os.getenv("XDG_RUNTIME_DIR") or tempfile.gettempdir())
    flatpak_id = os.getenv("FLATPAK_ID")
    # Inside Flatpak only app/<id> is shared between two instances of the sandbox.
    return base / "app" / flatpak_id if flatpak_id else base


class SingleInstance:
    def __init__(self, directory: Path) -> None:
        self._lock_path = directory / f"uptime-{os.getuid()}.lock"
        self._socket_path = directory / f"uptime-{os.getuid()}.sock"
        self._lock_file: IO[str] | None = None
        self._server: socket.socket | None = None

    def acquire(self) -> bool:
        """False when another copy holds the lock; it has then been asked to show its window."""
        lock_file = self._lock_path.open("w")
        try:
            fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)  # released by the kernel if we die
        except OSError:
            lock_file.close()
            self._ask_to_show()
            return False
        self._lock_file = lock_file
        self._socket_path.unlink(missing_ok=True)  # left behind by a crash
        self._server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self._server.bind(str(self._socket_path))
        self._server.listen()
        return True

    def on_second_launch(self, callback: Callable[[], None]) -> None:
        server = self._server
        if server is None:
            return

        def _wait() -> None:
            while True:
                try:
                    connection, _ = server.accept()
                except OSError:
                    return
                connection.close()
                callback()

        threading.Thread(target=_wait, daemon=True, name="single-instance").start()

    def _ask_to_show(self) -> None:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            try:
                client.connect(str(self._socket_path))
            except OSError:
                pass  # the first copy is still starting; it opens its window anyway
