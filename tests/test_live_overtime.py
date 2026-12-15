"""Totalul „live”: ziua de azi nu se scade cât e sub țintă, dar overtime-ul de azi se adaugă imediat."""
import tempfile
from datetime import datetime
from pathlib import Path

from controller import Controller
from core import DEFAULT_CONFIG, REST, WORK


def ctl(now):
    cfg = dict(DEFAULT_CONFIG, setup_done=True, dry_run=True, start_date="2026-11-25", carry_in_min=-338)   # −5:38 la început
    return Controller(Path(tempfile.mkdtemp()), cfg, post=None, clock=lambda: now)


def test_live_total_counts_overtime_only():
    c = ctl(datetime(2026, 11, 25, 12, 0))
    for t, k in [("08:00", WORK), ("12:00", REST), ("12:30", WORK)]:
        c.add_event(f"2026-11-25T{t}:00", k)
    s = c.state()                                                   # 3:30 lucrat: sub țintă → nu se scade
    assert s["total_prev_min"] == -338 and s["today_over_min"] == 0 and s["total_live_min"] == -338
    c.clock = lambda: datetime(2026, 11, 25, 16, 39)                # 8:09 lucrat → +0:09 overtime
    s = c.state()
    assert s["today_over_min"] == 9 and s["total_live_min"] == -329       # 5:29 de recuperat
    c.clock = lambda: datetime(2026, 11, 25, 22, 0)                 # 13:30 lucrat → +5:30, aproape la zi
    s = c.state()
    assert s["today_over_min"] == 330 and s["total_live_min"] == -8
    c.clock = lambda: datetime(2026, 11, 25, 23, 0)                 # peste: ore în plus
    assert c.state()["total_live_min"] == 52


def test_weekend_work_is_all_plus():
    c = ctl(datetime(2026, 11, 28, 12, 0))                          # sâmbătă, țintă 0
    c.add_event("2026-11-28T10:00:00", WORK)
    s = c.state()
    assert s["today_over_min"] == 120
