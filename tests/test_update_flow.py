"""Fluxul de actualizare zilnică (UpdateService): fără rețea, ceas și folder de instalare injectate."""
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import updater
from controller import Controller
from core import DEFAULT_CONFIG, load_config
from update_service import UpdateService

NOW = datetime(2026, 12, 15, 10, 0)
INFO = {"version": "1.1.0", "tag": "v1.1.0", "zip_url": "z", "sha256_url": "s", "notes": ""}


def make(tmp_path, inst="auto", **cfg):
    tmp_path.mkdir(parents=True, exist_ok=True)
    c = Controller(tmp_path, {**DEFAULT_CONFIG, **cfg}, None, clock=lambda: NOW)
    inst = tmp_path / "inst" if inst == "auto" else inst
    if inst:
        inst.mkdir(exist_ok=True)
    return c, UpdateService(c, install_dir=lambda: inst, version="1.0.0")


def fake_stage(monkeypatch, ok=True):
    def stage(info, inst, session=None):
        if not ok:
            return False, "Actualizarea a eșuat: x"
        monkeypatch.setattr(updater, "staged_version", lambda i: info["version"])
        return True, ""
    monkeypatch.setattr(updater, "download_and_stage", stage)


def test_should_check_once_per_hour_and_flag(tmp_path, monkeypatch):
    c, u = make(tmp_path)
    assert u.should_check(NOW)
    monkeypatch.setattr(updater, "latest_release", lambda s=None, timeout=15: None)
    u.check_and_stage(NOW)
    assert not u.should_check(NOW)
    assert not u.should_check(datetime(2026, 12, 15, 10, 59))
    assert u.should_check(datetime(2026, 12, 15, 11, 0))
    assert u.should_check(datetime(2026, 12, 16, 9, 0))
    assert load_config(tmp_path)["update_last_check"] == "2026-12-15T10:00:00"
    c.cfg["update_last_check"] = "2026-12-15"                 # format vechi (doar data) -> se verifică
    assert u.should_check(NOW)
    c2, u2 = make(tmp_path / "b", update_check=False)
    assert not u2.should_check(NOW)


def test_state_la_zi(tmp_path, monkeypatch):
    c, u = make(tmp_path)
    monkeypatch.setattr(updater, "latest_release", lambda s=None, timeout=15: {**INFO, "version": "1.0.0"})
    r = u.check_and_stage(NOW)
    assert r["state"] == "la_zi" and r["staged"] is None and r["current"] == "1.0.0"


def test_state_pregatit(tmp_path, monkeypatch):
    c, u = make(tmp_path)
    monkeypatch.setattr(updater, "latest_release", lambda s=None, timeout=15: INFO)
    fake_stage(monkeypatch)
    r = u.check_and_stage(NOW)
    assert r["state"] == "pregatit" and r["staged"] == "1.1.0" and r["latest"] == "1.1.0"
    assert "1.1.0" in r["message"]


def test_state_eroare_release_and_stage(tmp_path, monkeypatch):
    c, u = make(tmp_path)
    monkeypatch.setattr(updater, "latest_release", lambda s=None, timeout=15: None)
    assert u.check_and_stage(NOW)["state"] == "eroare"
    monkeypatch.setattr(updater, "latest_release", lambda s=None, timeout=15: INFO)
    monkeypatch.setattr(updater, "staged_version", lambda i: None)
    fake_stage(monkeypatch, ok=False)
    r = u.check_and_stage(NOW)
    assert r["state"] == "eroare" and r["staged"] is None


def test_state_doar_sursa(tmp_path, monkeypatch):
    c, u = make(tmp_path, inst=None)
    monkeypatch.setattr(updater, "latest_release", lambda s=None, timeout=15: INFO)
    called = []
    monkeypatch.setattr(updater, "download_and_stage", lambda *a, **k: called.append(1))
    r = u.check_and_stage(NOW)
    assert r["state"] == "doar_sursa" and r["staged"] is None and not called


def test_notice_once_per_day(tmp_path, monkeypatch):
    c, u = make(tmp_path)
    monkeypatch.setattr(updater, "staged_version", lambda i: None)
    assert u.take_update_notice(NOW) == ""                      # nimic pregătit
    monkeypatch.setattr(updater, "staged_version", lambda i: "1.1.0")
    t = u.take_update_notice(NOW)
    assert t == "Versiunea 1.1.0 e gata. Se instalează singură când nu folosești Pontix (sau Setări › Actualizează acum)."
    assert u.take_update_notice(NOW) == ""                      # a doua oară în aceeași zi
    assert load_config(tmp_path)["update_notified"] == "2026-12-15|1.1.0"
    monkeypatch.setattr(updater, "staged_version", lambda i: "1.1.1")   # altă versiune nouă în aceeași zi: se anunță iar
    assert "1.1.1" in u.take_update_notice(NOW)
    monkeypatch.setattr(updater, "staged_version", lambda i: "1.1.0")
    assert u.take_update_notice(datetime(2026, 12, 16, 9, 0)) == t
    monkeypatch.setattr(updater, "staged_version", lambda i: "1.0.0")   # deja instalată: nu e mai nouă
    assert u.take_update_notice(datetime(2026, 12, 17, 9, 0)) == ""


def test_status_without_network(tmp_path, monkeypatch):
    c, u = make(tmp_path, inst=None)
    assert u.status()["state"] == "doar_sursa"
    c, u = make(tmp_path / "x", update_check=False)
    monkeypatch.setattr(updater, "staged_version", lambda i: None)
    assert u.status()["state"] == "oprit" and u.status()["update_check"] is False


def test_save_settings_persists_update_check(tmp_path):
    c, _ = make(tmp_path)
    s = c.settings()
    assert s["update_check"] is True and s["version"]
    p = dict(week_target_h=[8, 8, 8, 8, 8, 0, 0], break_min=30, carry_in_min=0, start_date="", popup_repeat_min=10,
             autostart=False, pause_popup=True, dry_run=True, update_check=False)
    assert c.save_settings(p)["ok"]
    assert c.settings()["update_check"] is False
    assert load_config(tmp_path)["update_check"] is False

def test_save_settings_frames_off_reaches_state(tmp_path):
    """Setări › Aplicație › „Chenare la plăci”: implicit pornit; oprit → salvat în config și trimis în state (UI pune .no-frames)."""
    c, _ = make(tmp_path)
    assert c.settings()["frames"] is True and c.state()["frames"] is True
    p = dict(week_target_h=[8, 8, 8, 8, 8, 0, 0], break_min=30, carry_in_min=0, start_date="", popup_repeat_min=10,
             autostart=False, pause_popup=True, dry_run=True, frames=False)
    assert c.save_settings(p)["ok"]
    assert c.settings()["frames"] is False and c.state()["frames"] is False
    assert load_config(tmp_path)["frames"] is False
