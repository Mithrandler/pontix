"""Mesaje: „ai făcut cele 8 ore” și finalul de zi (pauză după ≥ 7:45 lucrate) cu salutul potrivit."""
import tempfile
from datetime import datetime
from pathlib import Path

from controller import Controller
from core import DEFAULT_CONFIG, REST, WORK


def ctl(now, **cfg):
    base = dict(DEFAULT_CONFIG, setup_done=True, dry_run=True, start_date=now.date().isoformat())
    return Controller(Path(tempfile.mkdtemp()), {**base, **cfg}, post=None, clock=lambda: now)


def day(c, iso, *pairs):
    for t, k in pairs:
        c.add_event(f"{iso}T{t}:00", k)


def test_end_of_day_friday_before_holidays():
    c = ctl(datetime(2026, 11, 27, 16, 40))                                    # vineri; 30.11 + 1.12 libere
    day(c, "2026-11-27", ("08:00", WORK), ("12:00", REST), ("12:30", WORK))      # 4:00 + 4:10 = 8:10
    r = c.toggle()
    assert r["ok"] and c.store.current_status(datetime(2026, 11, 27, 16, 41)) == REST
    m = r["end_of_day"]
    assert m.startswith("Zile libere plăcute (Sf. Andrei, Ziua Națională)!") and "Ne vedem miercuri, 2 decembrie." in m
    assert "Azi: 8:10 lucrat (+0:10)." in m and m.endswith("Ai în plus 10 minute.")   # calculul pornește azi


def test_end_of_day_greetings_and_threshold():
    c = ctl(datetime(2026, 11, 25, 16, 30), start_date="2026-11-25")           # miercuri
    day(c, "2026-11-25", ("08:00", WORK), ("12:00", REST), ("12:30", WORK))
    m = c.end_of_day_message(datetime(2026, 11, 25, 16, 30))                    # 8:00 lucrat
    assert m == "Seară bună! Azi: 8:00 lucrat (exact). Ești la zi."
    assert c.end_of_day_message(datetime(2026, 11, 25, 16, 0)) == ""             # 7:30 < 7:45: încă nu e final de zi
    c.set_day_off("2026-11-26", "CONCEDIU")                                      # mâine concediu
    assert c.end_of_day_message(datetime(2026, 11, 25, 16, 30)).startswith("Concediu plăcut! Ne vedem vineri, 27 noiembrie.")
    c.cfg["end_day_on"] = False
    assert c.end_of_day_message(datetime(2026, 11, 25, 16, 30)) == ""


def test_weekend_and_done_message():
    c = ctl(datetime(2026, 11, 20, 16, 45), start_date="2026-11-20")           # vineri normală
    day(c, "2026-11-20", ("08:00", WORK), ("12:00", REST), ("12:20", WORK))
    assert c.end_of_day_message(datetime(2026, 11, 20, 16, 45)).startswith("Weekend plăcut! Azi: 8:25 lucrat (+0:25). Ai în plus 25 de minute.")
    d = c.done_message(datetime(2026, 11, 20, 16, 45))
    assert d.startswith("Ai făcut cele 8 ore de azi ✓") and "Pauză doar 0:20 din 0:30" in d
    assert c.done_message(datetime(2026, 11, 20, 15, 0)) == ""                   # încă sub 8 h
    w = ctl(datetime(2026, 11, 28, 18, 0))                                       # sâmbătă: fără „8 ore”
    day(w, "2026-11-28", ("08:00", WORK))
    assert w.done_message(datetime(2026, 11, 28, 18, 0)) == ""


def test_messages_only_once_per_day():
    c = ctl(datetime(2026, 11, 25, 16, 40))
    day(c, "2026-11-25", ("08:00", WORK), ("12:00", REST), ("12:30", WORK))
    assert c.toggle()["end_of_day"]                                   # prima pauză după 7:45: mesaj
    c.clock = lambda: datetime(2026, 11, 25, 16, 43)
    assert c.toggle()["ok"]                                            # înapoi pe WORKING (după 2 min)
    c.clock = lambda: datetime(2026, 11, 25, 16, 46)
    r = c.toggle()
    assert r["ok"] and "end_of_day" not in r                           # a doua pauză în aceeași zi: fără mesaj
    t = datetime(2026, 11, 25, 16, 46)
    assert c.take_done_message(t) and c.take_done_message(t) == ""     # „8 ore”: o singură dată
    c2 = Controller(c.folder, c.cfg, post=None, clock=lambda: t)       # repornire în aceeași zi: tot nimic
    assert c2.take_done_message(t) == ""


def test_ro_dur():
    assert Controller._ro_dur(-338) == "5 ore și 38 de minute"
    assert Controller._ro_dur(61) == "1 oră și 1 minut" and Controller._ro_dur(20) == "20 de minute"
