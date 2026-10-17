import json
import urllib.request


def call_api(method: str, base_url: str, token: str, path: str, timeout: float) -> dict | None:
    request = urllib.request.Request(  # noqa: S310 — localhost only
        f"{base_url}/api/v1{path}",
        data=b"{}" if method == "POST" else None,
        headers={"X-Launch-Token": token, "Content-Type": "application/json"},
        method=method,
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
            return json.load(response)
    except Exception:  # noqa: BLE001 — the caller treats "no answer" as "not done"
        return None


def is_setup_completed(base_url: str, token: str) -> bool:
    request = urllib.request.Request(  # noqa: S310 — localhost only
        f"{base_url}/api/v1/setup", headers={"X-Launch-Token": token}
    )
    try:
        with urllib.request.urlopen(request, timeout=3.0) as response:  # noqa: S310
            return bool(json.load(response).get("isCompleted"))
    except Exception:  # noqa: BLE001 — can't tell, so show the window rather than hide it
        return False
