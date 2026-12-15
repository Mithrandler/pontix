"""Notificarea de la 7 ore lucrate: „Mai ai X minute de pauză.” (o dată pe zi, doar dacă pauza nu e luată complet)."""
import tempfile
from datetime import datetime
from pathlib import Path

from controller import Controller
from core import DEFAULT_CONFIG, REST, WORK


def ctl(rest=False):
    cfg = dict(DEFAULT_CONFIG, setup_done=True, dry_run=True, start_date="2026-11-25")
    c = Controller(Path(tempfile.mkdtemp()), cfg, post=None, clock=lambda: datetime(2026, 11, 25, 8, 0))
    c.add_event("2026-11-25T08:00:00", WORK)
    if rest:
        c.add_event("2026-11-25T12:00:00", REST)
        c.add_event("2026-11-25T12:10:00", WORK)              # pauză luată: doar 10 min
    return c


def at(h, m):
    return datetime(2026, 11, 25, h, m)


def test_warns_once_at_seven_hours_without_break():
    c = ctl()
    assert c.take_break_message(at(14, 59)) == ""                                   # 6:59 lucrate
    assert c.take_break_message(at(15, 0)) == "Mai ai 30 de minute de pauză pe care nu ți-ai luat."
    assert c.take_break_message(at(15, 30)) == ""                                   # o singură dată


def test_counts_only_missing_part():
    c = ctl(rest=True)                                                              # 10 min luate → mai are 20
    assert c.take_break_message(at(15, 10)) == "Mai ai 20 de minute de pauză pe care nu ți-ai luat."


def test_no_warning_when_break_done_or_switched_off():
    c = ctl(rest=True)
    c.add_event("2026-11-25T12:30:00", REST)
    c.add_event("2026-11-25T12:50:00", WORK)                                         # 10 + 20 = 30 min în total
    assert c.take_break_message(at(16, 0)) == ""
    c2 = ctl(); c2.cfg["break_warn_on"] = False
    assert c2.take_break_message(at(16, 0)) == ""


def test_break_left_text_at_reminder_time():
    c = ctl(rest=True)                                                              # pauză luată: doar 10 min
    assert c.break_left_text(at(13, 0)) == "Mai ai 20 de minute de pauză pe care nu ți-ai luat. E obligatorie, intră în program."
