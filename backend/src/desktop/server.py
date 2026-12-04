import socket
import threading
import time
import urllib.request

import uvicorn

_PORT_RETRY_COUNT = 5
_READY_TIMEOUT_SECONDS = 15.0


def bind_open_socket(host: str, start_port: int) -> socket.socket:
    for port in range(start_port, start_port + _PORT_RETRY_COUNT + 1):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):  # Windows: refuse to share the port
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:  # take the same port again right after a restart; a live listener still blocks it
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, port))
            sock.listen(socket.SOMAXCONN)
        except OSError:
            sock.close()
            continue
        return sock
    raise RuntimeError(f"No open port found near {start_port}")


def start_api_server(sock: socket.socket) -> uvicorn.Server:
    from src.api.app import app

    host, port = sock.getsockname()[:2]
    config = uvicorn.Config(app, host=host, port=port, log_level="info")
    server = uvicorn.Server(config)

    thread = threading.Thread(
        target=lambda: server.run(sockets=[sock]), daemon=True, name="uvicorn"
    )
    thread.start()
    return server


class BackendBoot:
    def __init__(self, sock: socket.socket, ready_timeout_seconds: float = _READY_TIMEOUT_SECONDS) -> None:
        self._ready_timeout = ready_timeout_seconds
        self._socket = sock
        self._host, self._port = sock.getsockname()[:2]
        self.ready = threading.Event()
        self.failed = False
        self.server: uvicorn.Server | None = None

    def start(self) -> None:
        threading.Thread(target=self._run, daemon=True, name="backend-boot").start()

    def stop(self) -> None:
        if self.server is not None:
            self.server.should_exit = True

    def _run(self) -> None:
        from src.shared.logger import logger

        try:
            self.server = start_api_server(self._socket)
            wait_until_ready(self._host, self._port, self._ready_timeout)
        except Exception:
            self.failed = True
            logger.exception("Backend failed to start")
        self.ready.set()


def wait_until_ready(host: str, port: int, timeout_seconds: float = _READY_TIMEOUT_SECONDS) -> None:
    deadline = time.monotonic() + timeout_seconds
    url = f"http://{host}:{port}/health"
    last_error: Exception | None = None
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.0):  # noqa: S310 — localhost only
                return
        except Exception as exc:  # noqa: BLE001 — retry regardless of cause
            last_error = exc
            time.sleep(0.2)
    raise RuntimeError(f"Backend did not become ready in time: {last_error}")
