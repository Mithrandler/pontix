"""Ținta de azi pe ecranul Azi: 8 h în zilele lucrătoare, 0 + motivul în weekend / sărbători / concediu.
Și orele țintă din noiembrie 2026 (144 până pe 25.11, 160 toată luna; 30.11 = Sf. Andrei)."""
import tempfile
from datetime import date, datetime
from pathlib import Path

from controller import Controller
from core import DEFAULT_CONFIG


def ctl(dt):
    cfg = dict(DEFAULT_CONFIG, setup_done=True, dry_run=True)
    return Controller(Path(tempfile.mkdtemp()), cfg, post=None, clock=lambda: dt)


def test_today_target_and_day_off_label():
    s = ctl(datetime(2026, 11, 27, 10, 0)).state()                    # vineri
    assert s["today_target_s"] == 8 * 3600 and s["day_off"] == ""
    s = ctl(datetime(2026, 11, 28, 10, 0)).state()                    # sâmbătă
    assert s["today_target_s"] == 0 and s["day_off"] == "Weekend"
    s = ctl(datetime(2026, 11, 30, 10, 0)).state()                    # luni, Sf. Andrei
    assert s["today_target_s"] == 0 and s["day_off"] == "Sărbătoare legală · Sf. Andrei"
    c = ctl(datetime(2026, 12, 3, 10, 0))
    c.set_day_off("2026-12-03", "CONCEDIU")
    assert c.state()["day_off"] == "Concediu" and c.state()["today_target_s"] == 0


def test_november_2026_targets():
    st = ctl(datetime(2026, 11, 26, 12, 0)).store
    h = lambda a, b: st.workday_target(a, b).total_seconds() / 3600
    assert h(date(2026, 11, 1), date(2026, 11, 25)) == 144             # până ieri (cifra din raport)
    assert h(date(2026, 11, 1), date(2026, 11, 26)) == 152
    assert h(date(2026, 11, 1), date(2026, 11, 30)) == 160             # „Month target” din raportul TimeTrack
    assert h(date(2026, 12, 1), date(2026, 12, 31)) == 168             # fără 1 și 25 decembrie
