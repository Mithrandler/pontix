import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import REST, WORK
from idle import IdleTracker, tick_diff_ms

T0 = datetime(2026, 11, 25, 10, 0, 0)


def test_tick_wraparound():
    assert tick_diff_ms(5000, 1000) == 4000
    assert tick_diff_ms(100, 0xFFFFFF00) == 0x100 + 100


def test_idle_event_after_activity_returns():
    t = IdleTracker(15 * 60)
    assert t.update(T0, 1, WORK) is None
    assert t.update(T0 + timedelta(minutes=14), 14 * 60, WORK) is None
    now = T0 + timedelta(minutes=15)                          # prag atins: idle de la 10:00
    assert t.update(now, 15 * 60, WORK) is None
    assert t.update(now + timedelta(minutes=10), 25 * 60, WORK) is None
    back = T0 + timedelta(minutes=40)
    ev = t.update(back, 2, WORK)
    assert ev == {"idle_from": T0, "idle_to": back - timedelta(seconds=2), "minutes": 39}
    assert t.update(back + timedelta(seconds=1), 1, WORK) is None   # resetat


def test_idle_not_tracked_outside_work_and_reset():
    t = IdleTracker(60)
    assert t.update(T0, 600, REST) is None and t.update(T0, 600, None) is None
    assert t.update(T0 + timedelta(seconds=1), 600, WORK) is None   # începe acum
    assert t.update(T0 + timedelta(seconds=2), 601, REST) is None   # a ieșit din WORK: reset
    assert t.update(T0 + timedelta(seconds=3), 0, WORK) is None