import base64
import ctypes
from ctypes import wintypes
from pathlib import Path

from src.application.common.constants.path import DATA_DIR, LOCAL_STATE_DIR
from src.application.interfaces.i_machine_key_protector import IMachineKeyProtector

_CRYPTPROTECT_UI_FORBIDDEN = 0x1


class _DataBlob(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_byte))]


def _to_blob(data: bytes) -> _DataBlob:
    buf = ctypes.create_string_buffer(data, len(data))
    return _DataBlob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_byte)))


def _from_blob(blob: _DataBlob) -> bytes:
    try:
        return ctypes.string_at(blob.pbData, blob.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(blob.pbData)


class DpapiKeyProtector(IMachineKeyProtector):
    """Windows only: the data can be read back by the same Windows account and nobody else."""

    @property
    def legacy_keyfile_paths(self) -> tuple[Path, ...]:
        return (LOCAL_STATE_DIR / "vault.key", DATA_DIR / "vault.key")

    def protect(self, data: bytes) -> str:
        blob_in = _to_blob(data)
        blob_out = _DataBlob()
        ok = ctypes.windll.crypt32.CryptProtectData(
            ctypes.byref(blob_in), None, None, None, None,
            _CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(blob_out),
        )
        if not ok:
            raise OSError("CryptProtectData failed")
        return base64.urlsafe_b64encode(_from_blob(blob_out)).decode()

    def unprotect(self, protected: str) -> bytes | None:
        try:
            raw = base64.urlsafe_b64decode(protected.encode())
        except (ValueError, UnicodeEncodeError):
            return None
        blob_in = _to_blob(raw)
        blob_out = _DataBlob()
        ok = ctypes.windll.crypt32.CryptUnprotectData(
            ctypes.byref(blob_in), None, None, None, None,
            _CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(blob_out),
        )
        if not ok:
            return None
        return _from_blob(blob_out)
