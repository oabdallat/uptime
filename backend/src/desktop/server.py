import socket
import threading
import time
import urllib.request

import uvicorn

_PORT_RETRY_COUNT = 5
_READY_TIMEOUT_SECONDS = 15.0


def find_open_port(host: str, start_port: int) -> int:
    for port in range(start_port, start_port + _PORT_RETRY_COUNT + 1):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            if sock.connect_ex((host, port)) != 0:
                return port
    raise RuntimeError(f"No open port found near {start_port}")


def start_api_server(host: str, port: int) -> uvicorn.Server:
    from src.api.app import app

    config = uvicorn.Config(app, host=host, port=port, log_level="info")
    server = uvicorn.Server(config)

    thread = threading.Thread(target=server.run, daemon=True, name="uvicorn")
    thread.start()
    return server


class BackendBoot:
    def __init__(self, host: str, port: int) -> None:
        self._host = host
        self._port = port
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
            self.server = start_api_server(self._host, self._port)
            wait_until_ready(self._host, self._port)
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
