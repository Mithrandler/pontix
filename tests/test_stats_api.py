"""Statistici: cheile noi din year() și scenariul 138:00 din 144:00 (dry-run, post=None)."""
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from controller import Controller
from core import DEFAULT_CONFIG, REST, WORK


def make(tmp_path):
    cfg = dict(DEFAULT_CONFIG, start_date="2026-11-01", dry_run=True, setup_done=True)
    c = Controller(tmp_path, cfg, post=None, clock=lambda: datetime(2026, 11, 26, 12, 40))
    for t, k in [("08:24:03", WORK), ("14:31:54", REST), ("15:04:57", WORK), ("15:32:58", REST), ("15:35:03", WORK),
                 ("15:37:21", REST), ("15:39:58", WORK), ("15:49:29", REST), ("15:52:35", WORK), ("16:31:31", REST)]:
        c.add_event(f"2026-11-25T{t}", k)
    for t, k in [("08:25:59", WORK), ("10:32:51", REST), ("10:34:56", WORK)]:
        c.add_event(f"2026-11-26T{t}", k)
    c.set_prior("2026-11", "2026-11-24", 130 * 60 + 33 + 23 / 60)   # 138:00 − 7:26:37 (pauza reală > 30 min)
    return c


def test_year_days_have_closed_and_today(tmp_path):
    y = make(tmp_path).year(2026)
    days = {d["iso"]: d for d in y["days"]}
    assert all("closed" in d and "today" in d for d in y["days"])
    assert days["2026-11-25"]["closed"] and not days["2026-11-25"]["today"]
    assert days["2026-11-26"]["today"] and not days["2026-11-26"]["closed"]
    assert sum(d["today"] for d in y["days"]) == 1


def test_november_tile_excludes_day_in_progress(tmp_path):
    c = make(tmp_path)
    y = c.year(2026)
    # exact ce face placa din JS: prior + doar zilele încheiate și numărate
    total = sum(p["diff_s"] for mm, p in y["prior"].items() if mm == 11)
    total += sum(d["diff_s"] for d in y["days"]
                 if d["m"] == 11 and d["closed"] and d["diff_s"] is not None)
    assert total == -6 * 3600
    # ziua în curs are diff_s propriu, dar nu trebuie adunat
    today = next(d for d in y["days"] if d["today"])
    assert today["diff_s"] is not None and today["diff_s"] != 0
    assert c.month(2026, 11)["final_min"] == -360
