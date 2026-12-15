"""Pornire automată cu Windows: valoare în HKCU\\...\\Run (fără drepturi de administrator).

Aplicația pornește cu --tray (doar icon, fără fereastră).
Funcțiile primesc numele cheii/valorii, ca testele să folosească o subcheie temporară.
"""
from __future__ import annotations

import sys
from pathlib import Path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "Pontix"
LEGACY_VALUE_NAME = "Pontaj"           # numele dinainte de redenumire; se șterge la enable/sync


def command() -> str:
    """Comanda care pornește aplicația în tray."""
    if getattr(sys, "frozen", False):                      # Pontix.exe (PyInstaller)
        return f'"{sys.executable}" --tray'
    pyw = Path(sys.executable).with_name("pythonw.exe")    # rulare din surse
    app = Path(__file__).resolve().with_name("app.py")
    return f'"{pyw}" "{app}" --tray'


def _winreg():
    import winreg
    return winreg


def is_enabled(key: str = RUN_KEY, name: str = VALUE_NAME) -> bool:
    w = _winreg()
    try:
        with w.OpenKey(w.HKEY_CURRENT_USER, key) as k:
            w.QueryValueEx(k, name)
            return True
    except FileNotFoundError:
        return False


def enable(key: str = RUN_KEY, name: str = VALUE_NAME, cmd: str | None = None) -> None:
    w = _winreg()
    with w.CreateKeyEx(w.HKEY_CURRENT_USER, key, 0, w.KEY_SET_VALUE) as k:
        w.SetValueEx(k, name, 0, w.REG_SZ, cmd or command())
    if name != LEGACY_VALUE_NAME:
        disable(key, LEGACY_VALUE_NAME)                    # șterge intrarea veche „Pontaj”, dacă există


def disable(key: str = RUN_KEY, name: str = VALUE_NAME) -> None:
    w = _winreg()
    try:
        with w.OpenKey(w.HKEY_CURRENT_USER, key, 0, w.KEY_SET_VALUE) as k:
            w.DeleteValue(k, name)
    except FileNotFoundError:
        pass


def sync(wanted: bool, key: str = RUN_KEY, name: str = VALUE_NAME) -> None:
    """Aliniază registrul cu setarea (și reface calea dacă exe-ul a fost mutat)."""
    if wanted:
        enable(key, name)
    else:
        if is_enabled(key, name):
            disable(key, name)
        if name != LEGACY_VALUE_NAME:
            disable(key, LEGACY_VALUE_NAME)
