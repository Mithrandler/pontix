"""Instanță unică: un mutex Windows cu nume, ca aplicația să nu pornească de două ori
(pornire manuală + pornire cu Windows, dublu-click repetat)."""
from __future__ import annotations

import ctypes

ERROR_ALREADY_EXISTS = 183
_handles: dict[str, int] = {}          # ținute vii cât rulează procesul


def acquire(name: str) -> bool:
    """True dacă suntem prima instanță cu acest nume."""
    k = ctypes.windll.kernel32
    k.CreateMutexW.restype = ctypes.c_void_p
    h = k.CreateMutexW(None, False, name)
    already = ctypes.get_last_error() == ERROR_ALREADY_EXISTS or k.GetLastError() == ERROR_ALREADY_EXISTS
    if already:
        if h:
            k.CloseHandle(ctypes.c_void_p(h))
        return False
    _handles[name] = h
    return True


def release(name: str) -> None:
    h = _handles.pop(name, None)
    if h:
        ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(h))


def message(text: str) -> None:
    try:
        ctypes.windll.user32.MessageBoxW(0, text, "Pontix", 0x40)
    except Exception:
        pass
