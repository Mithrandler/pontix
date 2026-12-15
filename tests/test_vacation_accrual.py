"""Concediu acumulat lună de lună (21/an ≈ 1,75/lună) și „disponibile azi”."""
import tempfile
from datetime import date, datetime
from pathlib import Path

from controller import Controller
from core import DEFAULT_CONFIG, vacation_accrued


def test_accrual_proportional():
    assert vacation_accrued(21, 2026, date(2026, 12, 31)) == 21
    assert vacation_accrued(21, 2026, date(2025, 12, 31)) == 0
    assert vacation_accrued(21, 2025, date(2026, 3, 1)) == 21             # an trecut = tot dreptul
    assert vacation_accrued(21, 2026, date(2026, 6, 30)) == 10.4          # 181/365 din 21
    assert vacation_accrued(21, 2026, date(2026, 11, 26)) == 19.0         # 330/365 din 21


def test_hr_scenario_5_available_on_26_nov():
    cfg = dict(DEFAULT_CONFIG, setup_done=True, dry_run=True, vacation_used_before=14, vacation_used_before_year=2026)
    c = Controller(Path(tempfile.mkdtemp()), cfg, post=None, clock=lambda: datetime(2026, 11, 26, 12, 0))
    v = c.dashboard()["vacation"]
    assert v["accrued"] == 19.0 and v["used"] == 14
    assert v["available_now"] == 5.0        # ca la HR: 5 zile până în prezent
    assert v["year_end"] == 7               # 21 - 14 la 31.12
