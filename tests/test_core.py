import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import (REST, WORK, Store, balance, estimated_departure, fmt,
                  month_summary, orthodox_easter, ro_holidays, summarize_day)


def dt(d, h, m=0):
    return datetime(d.year, d.month, d.day, h, m)


def store(tmp_path):
    return Store(tmp_path).load()


def test_easter():
    assert orthodox_easter(2025) == date(2025, 4, 20)
    assert orthodox_easter(2026) == date(2026, 4, 12)
    assert date(2026, 4, 10) in ro_holidays(2026)  # Vinerea Mare
    assert date(2026, 6, 1) in ro_holidays(2026)


def test_normal_day(tmp_path):
    s = store(tmp_path)
    d = date(2026, 11, 23)  # luni
    for h, m, k in [(8, 0, WORK), (12, 0, REST), (12, 30, WORK), (16, 30, REST)]:
        s.add_event(dt(d, h, m), k)
    r = summarize_day(s, d, dt(date(2026, 11, 24), 7))
    assert r.worked == timedelta(hours=8)
    assert r.rested == timedelta(minutes=30)
    assert r.diff == timedelta()
    assert r.departure == dt(d, 16, 30)


def test_long_break_is_minus(tmp_path):
    s = store(tmp_path)
    d = date(2026, 11, 24)
    for h, m, k in [(8, 0, WORK), (12, 0, REST), (13, 0, WORK), (16, 30, REST)]:
        s.add_event(dt(d, h, m), k)
    # regula HR (confirmată 16.12): prezență − pauza reală, minim 30 min → pauza de 1 h scade 30 min în plus
    nxt = dt(date(2026, 11, 25), 7)
    assert summarize_day(s, d, nxt).diff == -timedelta(minutes=30)
    assert summarize_day(s, d, nxt).rested == timedelta(hours=1)


def test_open_interval_today_and_estimate(tmp_path):
    s = store(tmp_path)
    d = date(2026, 11, 25)
    s.add_event(dt(d, 8), WORK)
    now = dt(d, 12)
    assert summarize_day(s, d, now).worked == timedelta(hours=4)   # azi: pauza neluată încă nu se scade
    # 8h net + 30 min pauză fixă = 16:30
    assert estimated_departure(s, now) == dt(d, 16, 30)
    assert s.current_status(now) == WORK
    assert s.next_kind(now) == REST


def test_next_kind_new_day(tmp_path):
    s = store(tmp_path)
    s.add_event(dt(date(2026, 11, 24), 16, 30), REST)
    assert s.next_kind(dt(date(2026, 11, 25), 8)) == WORK


def test_day_off_and_weekend(tmp_path):
    s = store(tmp_path)
    d = date(2026, 11, 26)
    s.set_day_off(d, "CONCEDIU")
    assert summarize_day(s, d, dt(date(2026, 11, 27), 9)).target == timedelta()
    assert summarize_day(s, date(2026, 11, 28), dt(date(2026, 11, 29), 9)).target == timedelta()
    # sărbătoare: 30 nov 2026 = luni
    assert summarize_day(s, date(2026, 11, 30), dt(date(2026, 12, 2), 9)).target == timedelta()


def test_balance_across_months(tmp_path):
    s = store(tmp_path)
    for d in (date(2026, 10, 30), date(2026, 11, 2)):  # vineri, luni
        s.add_event(dt(d, 8), WORK)
        s.add_event(dt(d, 17), REST)  # 9h prezență − 30 min = 8:30 lucrate = +30 min
    now = dt(date(2026, 11, 3), 7)
    assert balance(s, date(2026, 10, 30), date(2026, 11, 2), now) == timedelta(hours=1)
    nov = month_summary(s, 2026, 11, now)
    assert sum((x.diff for x in nov if x.day < date(2026, 11, 3)), timedelta()) == timedelta(minutes=30)
    assert balance(s, date(2026, 10, 30), date(2026, 11, 2), now,
                   carry_in=timedelta(minutes=-30)) == timedelta(minutes=30)


def test_fmt():
    assert fmt(timedelta(hours=5, minutes=24, seconds=30)) == "05:24:30"
    assert fmt(timedelta(minutes=-90), signed=True) == "-01:30:00"
    assert fmt(timedelta(minutes=5), signed=True) == "+00:05:00"


def test_persistence(tmp_path):
    s = store(tmp_path)
    s.add_event(dt(date(2026, 11, 25), 8), WORK)
    s.set_day_off(date(2026, 12, 24), "LIBER")
    s2 = Store(tmp_path).load()
    assert s2.events == s.events and s2.days_off == s.days_off


# ---------- răspuns server ----------

REAL_RESTING = """Current Time: 15:01:11.70

RESTING
* User: (username)
* Time worked: 06:07:51
* Time rested: 00:29:17

Press any key to continue . . .
"""


def test_parse_server_state_real_response():
    from core import parse_server_state, parse_server_times
    assert parse_server_state(REAL_RESTING) == REST
    assert parse_server_times(REAL_RESTING) == (timedelta(hours=6, minutes=7, seconds=51),
                                                timedelta(minutes=29, seconds=17))


def test_parse_server_state_working_and_none():
    from core import parse_server_state
    assert parse_server_state("WORKING\n* Time worked: 01:00:00\n* Time rested: 00:00:00") == WORK
    assert parse_server_state("RESTED") == REST
    # „Time rested" din corp nu e o stare
    assert parse_server_state("Time rested: 00:10:00") is None
    assert parse_server_state("") is None


# ---------- calendar / bilanț ----------

def _full_day(s, d, extra_min=0):
    s.add_event(dt(d, 8), WORK)
    s.add_event(dt(d, 12), REST)
    s.add_event(dt(d, 12, 30), WORK)
    s.add_event(dt(d, 16, 30) + timedelta(minutes=extra_min), REST)


def test_month_report_totals_and_carry(tmp_path):
    from core import month_report
    s = store(tmp_path)
    _full_day(s, date(2026, 10, 30), 60)     # vineri, +1h
    _full_day(s, date(2026, 11, 2))          # luni, 0
    _full_day(s, date(2026, 11, 3), -30)     # marți, -30m
    s.set_day_off(date(2026, 11, 4), "CONCEDIU")
    s.set_day_off(date(2026, 11, 5), "LIBER")
    now = dt(date(2026, 11, 6), 7)           # vineri dimineața, 6 nov încă fără ore
    start = date(2026, 10, 30)
    r = month_report(s, 2026, 11, now, start, timedelta(minutes=-10))
    assert r.carried == timedelta(minutes=50)            # -10m + 1h
    assert r.concediu == 1 and r.liber == 1
    assert r.missing == 0
    # 2,3 nov lucrate; 4,5 libere; 6 nov = azi, încă neîncheiată: nu intră în totaluri
    assert r.worked == timedelta(hours=15, minutes=30)
    assert r.target == timedelta(hours=16)
    assert r.diff == timedelta(minutes=-30)
    assert r.final == r.carried + r.diff
    # coerent cu balance() folosit de fereastra mică
    assert r.final == balance(s, start, now.date() - timedelta(days=1), now, timedelta(minutes=-10))


def test_month_report_missing_weekend_holiday_future(tmp_path):
    from core import month_report
    s = store(tmp_path)
    _full_day(s, date(2026, 11, 2))
    now = dt(date(2026, 11, 26), 9)
    r = month_report(s, 2026, 11, now, date(2026, 11, 2))
    kinds = {c.day.day: c.kind for c in r.cells}
    assert kinds[7] == "weekend" and kinds[30] == "holiday"
    by = {c.day.day: c for c in r.cells}
    assert by[3].missing and by[3].diff == timedelta(hours=-8)
    assert not by[26].missing            # azi nu e „fără pontaj" încă
    assert by[27].future and by[27].diff == timedelta()
    assert r.holidays == 1               # 30 nov = luni
    assert r.missing == 17               # zilele lucrătoare 3..25 nov


def test_month_report_future_month_keeps_balance(tmp_path):
    from core import month_report
    s = store(tmp_path)
    _full_day(s, date(2026, 11, 2), 60)
    now = dt(date(2026, 11, 3), 7)            # 2 nov e încheiată; azi (3 nov) nu intră
    r = month_report(s, 2026, 12, now, date(2026, 11, 2))
    assert r.carried == timedelta(hours=1) and r.final == timedelta(hours=1)
    assert r.worked == r.target == r.diff == timedelta()


def test_report_csv(tmp_path):
    from core import month_report, report_csv
    s = store(tmp_path)
    _full_day(s, date(2026, 11, 2), 15)
    now = dt(date(2026, 11, 3), 7)
    out = report_csv(month_report(s, 2026, 11, now, date(2026, 11, 2)))
    assert "2026-11-02;work;08:00;16:45;8:15;0:30;8:00;+0:15" in out
    assert "Total ore +/−;+0:15" in out  # azi (3 nov) e neîncheiată: nu intră în total


REAL_WORKING = """Current Time: 15:04:58.34

WORKING
* User: nume
* Time worked: 06:07:51
* Time rested: 00:33:03

Press any key to continue . . .
"""


def test_parse_server_state_real_working_response():
    from core import parse_server_state, parse_server_times
    assert parse_server_state(REAL_WORKING) == WORK
    assert parse_server_times(REAL_WORKING)[1] == timedelta(minutes=33, seconds=3)


def test_reads_files_with_bom(tmp_path):
    (tmp_path / "events.csv").write_text("2026-11-25T08:00:00,WORK\n", encoding="utf-8-sig")
    (tmp_path / "config.json").write_text('{"start_date": "2026-11-01"}', encoding="utf-8-sig")
    from core import load_config
    assert Store(tmp_path).load().events[0][1] == WORK
    assert load_config(tmp_path)["start_date"] == "2026-11-01"


# ---------- curl, config, segmente ----------

import pytest
from core import (CurlError, DEFAULT_CONFIG, day_segments, mask_url, parse_curl,
                  load_config, save_config)


def test_default_config_has_no_token():
    assert DEFAULT_CONFIG["url"] == ""
    assert "caconnect" not in str(DEFAULT_CONFIG)


def test_parse_curl_bash_with_headers_and_body():
    r = parse_curl("""curl -X PUT 'https://ex.test/api/x/abc123/resp?k=1' \\
        -H 'Authorization: Bearer tok:en' -H "Content-Type: application/json" \\
        --data-raw '{"a": 1}' --compressed -s""")
    assert r["url"] == "https://ex.test/api/x/abc123/resp?k=1"
    assert r["method"] == "PUT"
    assert r["headers"] == {"Authorization": "Bearer tok:en", "Content-Type": "application/json"}
    assert r["body"] == '{"a": 1}'


def test_parse_curl_windows_cmd_and_defaults():
    r = parse_curl('curl.exe -s -k "https://ex.test/p/1" ^\n -H "X-Id: 7"')
    assert r["url"] == "https://ex.test/p/1" and r["method"] == "POST"
    assert r["headers"] == {"X-Id": "7"} and r["body"] == ""
    assert parse_curl("https://ex.test/a")["url"] == "https://ex.test/a"      # doar URL
    assert parse_curl("curl --url=https://ex.test/b -d x=1")["body"] == "x=1"


def test_parse_curl_errors():
    for bad in ("", "curl -s", "curl 'https://ex.test/a", "curl ftp://ex.test/a"):
        with pytest.raises(CurlError):
            parse_curl(bad)


def test_mask_url_hides_token():
    m = mask_url("https://ex.test/api/checkin/SECRETTOKEN/p2/response")
    assert m == "https://ex.test/…/•••" and "SECRET" not in m
    assert mask_url("") == "" and mask_url("https://ex.test") == "https://ex.test"


def test_config_roundtrip_and_new_keys(tmp_path):
    (tmp_path / "config.json").write_text('{"url": "https://x.test/a"}', encoding="utf-8")
    c = load_config(tmp_path)
    assert c["url"] == "https://x.test/a" and c["target_min"] == 480 and c["break_min"] == 30
    c["target_min"] = 420
    save_config(tmp_path, c)
    assert load_config(tmp_path)["target_min"] == 420


def test_configurable_target(tmp_path):
    s = store(tmp_path)
    s.target = timedelta(hours=7)
    d = date(2026, 11, 23)
    s.add_event(dt(d, 8), WORK)
    s.add_event(dt(d, 15, 30), REST)     # 7:30 prezență − 30 min pauză fixă = 7h
    r = summarize_day(s, d, dt(date(2026, 11, 24), 7))
    assert r.target == timedelta(hours=7) and r.diff == timedelta()
    s.set_day_off(date(2026, 11, 25), "LIBER")      # zi liberă tot are țintă 0
    assert summarize_day(s, date(2026, 11, 25), dt(date(2026, 11, 26), 7)).target == timedelta()


def test_day_segments_normal_and_long_break(tmp_path):
    s = store(tmp_path)
    d = date(2026, 11, 24)
    for h, m, k in [(8, 0, WORK), (12, 0, REST), (13, 0, WORK), (16, 30, REST)]:
        s.add_event(dt(d, h, m), k)
    seg = day_segments(s, d, dt(date(2026, 11, 25), 7))
    assert [(x.kind, x.start.hour, x.end.hour, x.over) for x in seg] == [
        (WORK, 8, 12, False), (REST, 12, 12, False), (REST, 12, 13, True), (WORK, 13, 16, False)]
    ok = [x for x in seg if x.kind == REST and not x.over][0]
    assert ok.end - ok.start == timedelta(minutes=30)
    bad = [x for x in seg if x.over][0]
    assert bad.end - bad.start == timedelta(minutes=30)


def test_day_segments_cumulative_break_and_open_today(tmp_path):
    s = store(tmp_path)
    d = date(2026, 11, 25)
    for h, m, k in [(8, 0, WORK), (10, 0, REST), (10, 20, WORK), (12, 0, REST)]:
        s.add_event(dt(d, h, m), k)
    seg = day_segments(s, d, dt(d, 12, 25))     # pauză azi în curs: 20 min + 25 min = 45
    over = [x for x in seg if x.over]
    assert len(over) == 1 and over[0].end - over[0].start == timedelta(minutes=15)
    assert seg[-1].end == dt(d, 12, 25)
    # zi trecută: ultimul REST = plecare, fără segment
    past = day_segments(s, d, dt(date(2026, 11, 26), 7))
    assert all(x.end <= dt(d, 12) for x in past)


# ---------- program pe zile, concediu ----------

def test_week_targets_friday_and_saturday(tmp_path):
    s = store(tmp_path)
    s.week_targets[4] = timedelta(hours=6)
    s.week_targets[5] = timedelta(hours=4)
    fri, sat = date(2026, 11, 27), date(2026, 11, 28)
    s.add_event(dt(fri, 8), WORK)
    s.add_event(dt(fri, 14, 30), REST)
    s.add_event(dt(sat, 9), WORK)
    s.add_event(dt(sat, 12), REST)
    now = dt(date(2026, 11, 29), 9)
    r = summarize_day(s, fri, now)
    assert r.target == timedelta(hours=6) and r.diff == timedelta()
    r = summarize_day(s, sat, now)
    assert r.target == timedelta(hours=4) and r.diff == timedelta(hours=-1, minutes=-30)
    from core import day_cell
    assert day_cell(s, sat, now, fri).kind == "work"
    assert day_cell(s, date(2026, 11, 29), now, fri).kind == "weekend"


def test_default_schedule_and_target_property(tmp_path):
    from core import is_workday
    s = store(tmp_path)
    assert s.target == timedelta(hours=8)
    assert [t.total_seconds() // 3600 for t in s.week_targets] == [8, 8, 8, 8, 8, 0, 0]
    assert is_workday(date(2026, 11, 25), {}) and not is_workday(date(2026, 11, 28), {})
    s.target = timedelta(hours=7)
    assert s.week_targets[4] == timedelta(hours=7) and s.week_targets[5] == timedelta()
    assert not s.is_workday(date(2026, 11, 30))          # sărbătoare
    s.set_day_off(date(2026, 11, 25), "LIBER")
    assert not s.is_workday(date(2026, 11, 25))


def test_vacation_summary(tmp_path):
    from core import vacation_summary
    s = store(tmp_path)
    for d in (date(2026, 11, 23), date(2026, 11, 24), date(2026, 11, 26)):
        s.set_day_off(d, "CONCEDIU")
    s.set_day_off(date(2026, 11, 27), "LIBER")             # nu e concediu
    s.set_day_off(date(2026, 11, 28), "CONCEDIU")          # sâmbătă: nu se numără
    s.set_day_off(date(2026, 11, 30), "CONCEDIU")          # sărbătoare: nu se numără
    s.set_day_off(date(2027, 1, 4), "CONCEDIU")            # alt an
    v = vacation_summary(s, 2026, date(2026, 11, 25), 21, 2)
    assert v == {"year": 2026, "entitled": 21, "carried": 2, "used": 2, "planned": 1,
                 "remaining": 20}
    s.week_targets[5] = timedelta(hours=4)                 # sâmbăta lucrătoare acum
    assert vacation_summary(s, 2026, date(2026, 11, 25), 21, 0)["planned"] == 2


def test_legal_day_off_not_deducted_from_vacation(tmp_path):
    """Zi liberă legală (deces în familie etc.): țintă 0, nu scade din cele 21 de zile."""
    from core import day_cell, vacation_summary
    s = store(tmp_path)
    for d in (date(2026, 12, 10), date(2026, 12, 11), date(2026, 12, 14)):
        s.set_day_off(d, "LEGAL")
        assert not s.is_workday(d)
    v = vacation_summary(s, 2026, date(2026, 12, 15), 21, 0)
    assert v["used"] == 0 and v["planned"] == 0 and v["remaining"] == 21
    c = day_cell(s, date(2026, 12, 10), dt(date(2026, 12, 15), 9), date(2026, 11, 1))
    assert c.kind == "legal" and c.summary.target == timedelta()


def test_day_without_target_deducts_nothing(tmp_path):
    """Weekend / sărbătoare: pauza fixă de 30 min NU se scade; tot ce lucrezi e în plus."""
    s = store(tmp_path)
    sat = date(2026, 11, 28)
    s.add_event(dt(sat, 9), WORK)
    s.add_event(dt(sat, 12), REST)
    r = summarize_day(s, sat, dt(date(2026, 11, 29), 9))
    assert r.target == timedelta() and r.worked == timedelta(hours=3) and r.diff == timedelta(hours=3)


def test_reconcile_external():
    from core import reconcile_external
    s = Store(Path("."))
    s.events = [(datetime(2026, 11, 25, 9, 0), WORK)]
    now = datetime(2026, 11, 25, 10, 5)
    h = lambda a, b: (timedelta(minutes=a), timedelta(minutes=b))
    assert reconcile_external(s, now, WORK, h(60, 5), timedelta(minutes=30)) == datetime(2026, 11, 25, 10, 0)
    assert reconcile_external(s, now, REST, h(65, 0), timedelta(minutes=30)) is None      # server la fel cu local
    assert reconcile_external(s, now, WORK, None, timedelta(minutes=30)) is None
    assert reconcile_external(s, now, WORK, h(0, 5), timedelta(minutes=30)) is None       # server resetat
    assert reconcile_external(s, now, WORK, h(60, 0), timedelta(minutes=30)) is None      # delta 0
    assert reconcile_external(s, now, WORK, h(60, 200), timedelta(minutes=30)) is None    # ar cădea înainte de ultimul eveniment: nu inventăm
