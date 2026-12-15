"""„Până la ținta zilei": muncă rămasă (fără pauză) și ora la care se termină; pauza neluată se tratează separat."""
import tempfile
from datetime import datetime
from pathlib import Path

from controller import Controller
from core import DEFAULT_CONFIG, REST, WORK


def ctl(now, events):
    cfg = dict(DEFAULT_CONFIG, setup_done=True, dry_run=True, start_date="2026-11-25")
    c = Controller(Path(tempfile.mkdtemp()), cfg, post=None, clock=lambda: now)
    for t, k in events:
        c.add_event(f"2026-11-25T{t}:00", k)
    return c


def hms(s):
    return s // 3600, s % 3600 // 60


def test_pause_already_taken_eight_hours_equals_leave_time():
    s = ctl(datetime(2026, 11, 25, 15, 0), [("08:25", WORK), ("12:00", REST), ("12:30", WORK)]).state()
    assert s["worked_s"] == 6 * 3600 + 5 * 60                        # 3:35 + 2:30
    assert s["work_left_s"] == 1 * 3600 + 55 * 60                    # 8:00 − 6:05
    assert hms(s["eight_at_s"]) == (16, 55) and s["pause_left_s"] == 0
    assert s["est"] == "16:55"                                       # pauza luată: plecarea = ora celor 8 ore


def test_pause_not_taken_leave_is_later_than_eight_hours():
    s = ctl(datetime(2026, 11, 25, 15, 0), [("08:00", WORK)]).state()
    assert s["work_left_s"] == 3600 and hms(s["eight_at_s"]) == (16, 0)
    assert s["pause_left_s"] == 1800 and s["est"] == "16:30"         # + pauza obligatorie rămasă


def test_nothing_left_after_target_and_no_row_without_status():
    s = ctl(datetime(2026, 11, 25, 17, 0), [("08:00", WORK)]).state()
    assert s["work_left_s"] == 0 and s["eight_at_s"] is None
    s0 = ctl(datetime(2026, 11, 25, 9, 0), []).state()
    assert s0["eight_at_s"] is None                                   # nu ai pontat azi