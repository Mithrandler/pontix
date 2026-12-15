"""Notificări de overtime la ORA FIXĂ a totalului (5 ore → 4 ore…) și „Ești la zi!” la 0 — fiecare o singură dată."""
import tempfile
from datetime import datetime
from pathlib import Path

from controller import Controller
from core import DEFAULT_CONFIG, WORK


def ctl(carry):
    cfg = dict(DEFAULT_CONFIG, setup_done=True, dry_run=True, start_date="2026-11-25", carry_in_min=carry)
    c = Controller(Path(tempfile.mkdtemp()), cfg, post=None, clock=lambda: datetime(2026, 11, 25, 8, 0))
    c.add_event("2026-11-25T08:00:00", WORK)                  # lucru continuu de la 8:00 (țintă 8 h)
    return c


def at(h, m):
    return datetime(2026, 11, 25, h, m)


def test_round_hours_of_total_not_of_overtime():
    c = ctl(-354)                                             # 5:54 de recuperat dimineața
    assert c.take_over_messages(at(16, 0)) == []              # 8:00 lucrat, total −5:54
    assert c.take_over_messages(at(16, 53)) == []             # +0:53 → −5:01
    assert c.take_over_messages(at(16, 54)) == ["Ai mai recuperat o oră. Mai ai de recuperat 5 ore."]   # −5:00
    assert c.take_over_messages(at(17, 0)) == []              # +1:00 overtime, total −4:54: NU (nu e oră fixă)
    assert c.take_over_messages(at(17, 54)) == ["Ai mai recuperat o oră. Mai ai de recuperat 4 ore."]
    c2 = Controller(c.folder, c.cfg, post=None, clock=lambda: at(17, 55))                              # repornire
    assert c2.take_over_messages(at(17, 55)) == []


def test_zero_and_plus():
    c = ctl(-90)                                              # 1:30 de recuperat
    assert c.take_over_messages(at(16, 30)) == ["Ai mai recuperat o oră. Mai ai de recuperat 1 oră."]
    assert c.take_over_messages(at(17, 30)) == ["Ești la zi! Ai recuperat toate orele. De acum, ce lucrezi e în plus."]
    assert c.take_over_messages(at(18, 30)) == ["Ai 1 oră în plus în total. Ce lucrezi acum e în plus."]


def test_no_zero_if_already_plus_and_switch_off():
    c = ctl(30)                                               # dimineața deja +0:30
    assert c.take_over_messages(at(16, 30)) == ["Ai 1 oră în plus în total. Ce lucrezi acum e în plus."]
    c3 = ctl(-600)
    c3.cfg["over_notify_on"] = False
    assert c3.take_over_messages(at(18, 0)) == []
