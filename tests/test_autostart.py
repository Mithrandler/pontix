import sys
import winreg
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import autostart

KEY = r"Software\PontixTest\Run"


@pytest.fixture(autouse=True)
def clean_key():
    def wipe():
        for sub in (KEY, r"Software\PontixTest"):
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, sub)
            except FileNotFoundError:
                pass
    wipe()
    yield
    wipe()


def test_enable_disable_roundtrip():
    assert not autostart.is_enabled(KEY, "T")
    autostart.enable(KEY, "T", cmd='"C:\\x\\Pontix.exe" --tray')
    assert autostart.is_enabled(KEY, "T")
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY) as k:
        assert winreg.QueryValueEx(k, "T")[0] == '"C:\\x\\Pontix.exe" --tray'
    autostart.disable(KEY, "T")
    assert not autostart.is_enabled(KEY, "T")
    autostart.disable(KEY, "T")          # a doua oară nu crapă


def test_sync_and_command():
    autostart.sync(True, KEY, "T")
    assert autostart.is_enabled(KEY, "T")
    autostart.sync(False, KEY, "T")
    assert not autostart.is_enabled(KEY, "T")
    assert autostart.command().endswith("--tray")


def test_real_run_key_untouched():
    # testele nu scriu în cheia reală: valoarea „Pontix" nu e creată de test
    assert autostart.RUN_KEY != KEY


def _set(name, val="x"):
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, KEY, 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, name, 0, winreg.REG_SZ, val)


def test_default_name_is_pontix():
    assert autostart.VALUE_NAME == "Pontix" and autostart.LEGACY_VALUE_NAME == "Pontaj"


def test_enable_removes_legacy_value():
    _set("Pontaj", '"C:\\old\\Pontaj.exe" --tray')
    _set("Altceva", "pastrat")
    autostart.enable(KEY, "Pontix", cmd='"C:\\x\\Pontix.exe" --tray')
    assert autostart.is_enabled(KEY, "Pontix")
    assert not autostart.is_enabled(KEY, "Pontaj")
    assert autostart.is_enabled(KEY, "Altceva")


def test_sync_removes_legacy_value_both_ways():
    _set("Pontaj")
    autostart.sync(True, KEY, "Pontix")
    assert autostart.is_enabled(KEY, "Pontix") and not autostart.is_enabled(KEY, "Pontaj")
    _set("Pontaj")
    autostart.sync(False, KEY, "Pontix")
    assert not autostart.is_enabled(KEY, "Pontix") and not autostart.is_enabled(KEY, "Pontaj")