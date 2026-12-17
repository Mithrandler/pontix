import pytest
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from controller import Controller
from core import DEFAULT_CONFIG, REST, WORK, Store, balance, load_config

SECRET = "https://example.invalid/token-SECRET123"
RESTING = "RESTING\n* Time worked: 06:07:51\n* Time rested: 00:29:17\n"


def make(tmp_path, post, now=datetime(2026, 11, 25, 9, 0)):
    cfg = {**DEFAULT_CONFIG, "url": SECRET}
    return Controller(tmp_path, cfg, post, clock=lambda: now)


def test_toggle_records_server_state(tmp_path):
    c = make(tmp_path, lambda: "WORKING\n* Time worked: 00:00:00\n* Time rested: 00:00:00")
    r = c.toggle()
    assert r["ok"] and c.store.events[-1][1] == WORK
    # serverul zice RESTING deși local ar urma WORK -> contează serverul
    c._post = lambda: RESTING
    c.clock = lambda: datetime(2026, 11, 25, 9, 10)
    r = c.toggle()
    assert c.store.events[-1][1] == REST and r["state"]["label"] == "PAUZĂ"
    c._post = lambda: RESTING          # a doua oară REST: tot starea serverului
    c.clock = lambda: datetime(2026, 11, 25, 9, 20)
    r = c.toggle()
    assert c.store.events[-1][1] == REST and "Serverul e pe PAUZĂ" in r["note"]


def test_unrecognized_response_saves_nothing(tmp_path):
    # serverul răspunde „0" când refuză comutarea: în jurnal nu intră nimic
    c = make(tmp_path, lambda: "0")
    r = c.toggle()
    assert not r["ok"] and r["refused"] and "răspuns: 0" in r["error"]
    assert c.store.events == []
    assert (tmp_path / "last_response.txt").read_text(encoding="utf-8") == "0"
    # răspuns lung/cu URL nu e afișat în mesaj
    c2 = make(tmp_path, lambda: "<html>https://x.test/tok</html>")
    r2 = c2.toggle()
    assert not r2["ok"] and "x.test" not in r2["error"] and c2.store.events == []

def test_post_failure_saves_nothing_and_hides_url(tmp_path):
    def boom():
        raise RuntimeError(f"connection failed to {SECRET}")
    c = make(tmp_path, boom)
    r = c.toggle()
    assert not r["ok"] and c.store.events == []
    assert "SECRET" not in r["error"] and "example.invalid" not in r["error"]


def test_empty_response_blocks_two_minutes(tmp_path):
    # cazul colegului (16.12): răspuns gol la primul setup -> butonul se blochează 2 min, nu se poate re-apăsa imediat
    now = [datetime(2026, 11, 25, 9, 0)]
    c = Controller(tmp_path, {**DEFAULT_CONFIG, "url": SECRET}, lambda: "", clock=lambda: now[0])
    r = c.toggle()
    assert not r["ok"] and r["refused"] and r["cooldown_s"] == 125 and c.store.events == []
    assert "2 minute" in r["error"]
    c._post = lambda: "WORKING\n* Time worked: 00:00:00\n* Time rested: 00:00:00"
    now[0] = datetime(2026, 11, 25, 9, 1)
    r = c.toggle()
    assert not r["ok"] and r["cooldown_s"] == 65 and c.store.events == []      # tot blocat, nimic trimis
    assert c.state()["cooldown_s"] == 65
    # blocarea rezistă la repornire (config salvat)
    c2 = Controller(tmp_path, load_config(tmp_path), c._post, clock=lambda: now[0])
    assert c2.state()["cooldown_s"] == 65
    now[0] = datetime(2026, 11, 25, 9, 2, 6)
    assert c.toggle()["ok"] and c.store.events[-1][1] == WORK


def test_network_error_blocks_two_minutes(tmp_path):
    def boom():
        raise ConnectionError("no route")
    c = make(tmp_path, boom)
    r = c.toggle()
    assert not r["ok"] and r["cooldown_s"] == 125 and "internetul" in r["error"]


def test_server_reset_detected_on_second_zero(tmp_path):
    zero_rest = "RESTING\n* Time worked: 00:00:00\n* Time rested: 03:10:00\n"
    zero_work = "WORKING\n* Time worked: 00:00:00\n* Time rested: 03:15:00\n"
    now = [datetime(2026, 11, 25, 8, 0)]
    c = Controller(tmp_path, {**DEFAULT_CONFIG, "url": SECRET}, lambda: "WORKING\n* Time worked: 00:00:00\n* Time rested: 00:00:00",
                   clock=lambda: now[0])
    assert c.toggle()["ok"]                                   # 08:00 intrare: 0:00 e normal, nu se numără
    assert c.cfg.get("srv_zero") is None
    now[0] = datetime(2026, 11, 25, 12, 0); c._post = lambda: zero_rest
    r = c.toggle()
    assert r["ok"] and "server_reset" not in r and c.cfg["srv_zero"]["n"] == 1   # prima dată: doar se ține minte
    now[0] = datetime(2026, 11, 25, 15, 0); c._post = lambda: zero_work
    r = c.toggle()
    assert r["ok"] and "Orele tale sunt păstrate" in r["server_reset"]
    assert c.cfg["server_reset_days"] == ["2026-11-25"]
    assert c.month(2026, 11)["days"][24]["server_reset"] is True
    assert c.state()["worked_s"] >= 4 * 3600 - 1800          # orele din Pontix rămân
    now[0] = datetime(2026, 11, 25, 16, 0); c._post = lambda: zero_rest
    assert "server_reset" not in c.toggle()                    # o singură notificare pe zi


def test_dry_run_never_posts(tmp_path):
    c = make(tmp_path, None)
    r = c.toggle()
    assert r["state"]["dry_run"] and c.store.events[-1][1] == WORK


def test_month_day_and_corrections(tmp_path):
    c = make(tmp_path, None, now=datetime(2026, 11, 26, 9, 0))
    assert c.add_event("2026-11-25T08:00:00", WORK)["ok"]
    assert c.add_event("2026-11-25T16:30:00", REST)["ok"]
    assert not c.add_event("rau", WORK)["ok"]
    d = c.day("2026-11-25")
    assert d["worked"] == "8:00" and len(d["events"]) == 2   # 8:30 prezență − 30 min pauză fixă
    assert c.set_day_off("2026-11-24", "CONCEDIU")["ok"]
    assert not c.set_day_off("2026-11-24", "ALTCEVA")["ok"]
    m = c.month(2026, 11)
    assert m["concediu"] == 1
    assert c.delete_event("2026-11-25T16:30:00")["ok"]
    assert len(c.day("2026-11-25")["events"]) == 1


def test_export_csv_file(tmp_path):
    c = make(tmp_path, None)
    c.add_event("2026-11-25T08:00:00", WORK)
    out = tmp_path / "x.csv"
    assert c.export_csv(2026, 11, str(out))["ok"]
    assert out.read_text(encoding="utf-8-sig").startswith("Data;Tip")


# ---------- setări, curl, POST din config, date grafice ----------

CURL = "curl -X POST 'https://new.test/api/SECRET999/resp' -H 'X-Key: abc' -d 'a=1'"
FORM = dict(curl="", target_h=8, break_min=30, popup_repeat_min=10, carry_in_min=0,
            start_date="", autostart=False, pause_popup=True, dry_run=False)


def test_not_configured_blocks_toggle(tmp_path):
    cfg = {**DEFAULT_CONFIG}
    c = Controller(tmp_path, cfg, clock=lambda: datetime(2026, 11, 25, 9, 0))
    assert not c.settings()["configured"] and not c.state()["configured"]
    r = c.toggle()
    assert not r["ok"] and r["need_setup"] and c.store.events == []


def test_analyze_and_save_curl_never_exposes_url(tmp_path):
    c = Controller(tmp_path, {**DEFAULT_CONFIG}, clock=lambda: datetime(2026, 11, 25, 9, 0))
    a = c.analyze_curl(CURL)
    assert a["ok"] and a["method"] == "POST" and a["headers_n"] == 1 and a["has_body"]
    assert "SECRET999" not in str(a)
    assert not c.analyze_curl("curl -s")["ok"]
    r = c.save_settings({**FORM, "curl": CURL})
    assert r["ok"] and r["settings"]["configured"] and "SECRET999" not in str(r)
    cfg = load_config(tmp_path)                    # persistat
    assert cfg["url"].endswith("SECRET999/resp") and cfg["headers"] == {"X-Key": "abc"}


def test_save_settings_keeps_url_without_new_curl_and_applies_target(tmp_path):
    c = make(tmp_path, None)
    old = c.cfg["url"]
    r = c.save_settings({**FORM, "target_h": 7, "break_min": 45, "carry_in_min": -20,
                         "start_date": "2026-11-01", "dry_run": True})
    assert r["ok"] and c.cfg["url"] == old
    assert c.store.target.total_seconds() == 7 * 3600 and c.break_td.total_seconds() == 45 * 60
    assert load_config(tmp_path)["carry_in_min"] == -20
    st = r["state"]
    assert st["target_s"] == 7 * 3600 and st["break_s"] == 45 * 60 and st["dry_run"]


@pytest.mark.parametrize("bad", [dict(target_h=0), dict(target_h=30), dict(break_min=-1),
                                 dict(popup_repeat_min=0), dict(start_date="31/12"),
                                 dict(curl="nu e curl"), dict(carry_in_min="abc")])
def test_save_settings_rejects_invalid(tmp_path, bad):
    c = make(tmp_path, None)
    before = dict(c.cfg)
    r = c.save_settings({**FORM, **bad})
    assert not r["ok"] and c.cfg == before


def test_notify_style_default_save_and_reject(tmp_path):
    c = make(tmp_path, None)
    assert c.settings()["notify_style"] == "pontix"                 # implicit: cardul Pontix, doar unul
    assert c.save_settings({**FORM, "notify_style": "windows"})["ok"]
    assert load_config(tmp_path)["notify_style"] == "windows" and c.settings()["notify_style"] == "windows"
    assert c.save_settings({**FORM, "notify_style": "off"})["ok"] and c.cfg["notify_style"] == "off"
    r = c.save_settings({**FORM, "notify_style": "ambele"})
    assert not r["ok"] and c.cfg["notify_style"] == "off"


def test_http_send_uses_config(tmp_path, monkeypatch):
    import requests
    seen = {}

    class R:
        text = "WORKING\n* Time worked: 00:00:00\n* Time rested: 00:00:00"
        def raise_for_status(self): pass

    def fake(method, url, headers=None, data=None, timeout=None):
        seen.update(method=method, url=url, headers=headers, data=data)
        return R()
    monkeypatch.setattr(requests, "request", fake)
    c = Controller(tmp_path, {**DEFAULT_CONFIG}, clock=lambda: datetime(2026, 11, 25, 9, 0))
    assert c.save_settings({**FORM, "curl": CURL})["ok"]
    r = c.toggle()
    assert r["ok"] and seen["method"] == "POST" and seen["url"].endswith("SECRET999/resp")
    assert seen["headers"] == {"X-Key": "abc"} and seen["data"] == b"a=1"
    assert c.store.events[-1][1] == WORK


def test_rest_over_uses_configured_break(tmp_path):
    c = make(tmp_path, None, now=datetime(2026, 11, 25, 13, 0))
    c.add_event("2026-11-25T08:00:00", WORK)
    c.add_event("2026-11-25T12:10:00", REST)      # 50 min de pauză la 13:00
    assert c.state()["rest_over"]
    c.save_settings({**FORM, "break_min": 60})
    assert not c.state()["rest_over"]


def test_month_has_chart_data(tmp_path):
    c = make(tmp_path, None, now=datetime(2026, 11, 26, 9, 0))
    for t, k in [("08:00", WORK), ("12:00", REST), ("13:00", WORK), ("16:30", REST)]:
        c.add_event(f"2026-11-24T{t}:00", k)
    m = c.month(2026, 11)
    d = next(x for x in m["days"] if x["iso"] == "2026-11-24")
    assert d["rested_s"] == 3600 and m["break_s"] == 1800
    over = [s for s in d["segments"] if s["over"]]
    assert len(over) == 1 and over[0]["e"] - over[0]["s"] == 1800
    assert d["diff_s"] == -1800      # pauza de 1 h: se scade întreagă (minim 30 min) → −0:30
    # totalul cumulat de pe ultima zi numărată = balance()
    last = [x for x in m["days"] if x["cum_s"] is not None][-1]
    now = datetime(2026, 11, 26, 9, 0)
    assert last["cum_s"] == int(balance(c.store, c._start(now), now.date() - timedelta(days=1), now,
                                        c._carry_in()).total_seconds())
    assert next(x for x in m["days"] if x["iso"] == "2026-11-27")["cum_s"] is None


def test_switch_cooldown_two_minutes(tmp_path):
    t = {"now": datetime(2026, 11, 25, 9, 0, 0)}
    c = Controller(tmp_path, {**DEFAULT_CONFIG, "url": SECRET}, lambda: "WORKING",
                   clock=lambda: t["now"])
    assert c.toggle()["ok"]
    t["now"] = datetime(2026, 11, 25, 9, 1, 10)        # după 70 s: refuzat, fără POST
    c._post = lambda: (_ for _ in ()).throw(AssertionError("nu trebuie trimis"))
    r = c.toggle()
    assert not r["ok"] and r["cooldown_s"] == 55 and "0:55" in r["error"]     # 120 s + 5 s marjă de rețea
    assert c.state()["cooldown_s"] == 55 and len(c.store.events) == 1
    t["now"] = datetime(2026, 11, 25, 9, 2, 4)         # 124 s: încă blocat (marjă 5 s)
    assert c.state()["cooldown_s"] == 1
    t["now"] = datetime(2026, 11, 25, 9, 2, 5)         # 125 s: permis
    c._post = lambda: "RESTING\n* User: Ion Popescu"
    assert c.toggle()["ok"] and c.store.events[-1][1] == REST
    assert c.state()["cooldown_s"] == 125
    assert c.cfg["employee_name"] == "Ion Popescu"      # numele vine din răspunsul serverului
    # corecție manuală în trecut nu blochează comutarea
    c.add_event("2026-11-25T08:00:00", WORK)
    t["now"] = datetime(2026, 11, 25, 9, 5, 0)
    assert c.state()["cooldown_s"] == 0


# ---------- program, luni închise, panouri, mementouri, inactivitate ----------

def test_week_settings_roundtrip_and_validation(tmp_path):
    c = make(tmp_path, None)
    wk = [8, 8, 8, 8, 6, 4, 0]
    r = c.save_settings({**FORM, "week_target_h": wk, "vacation_days": 25, "vacation_carry": 3,
                         "remind_start": "09:00", "remind_end_on": False, "idle_min": 20,
                         "idle_on": False})
    assert r["ok"]
    s = r["settings"]
    assert s["week_target_h"] == [8, 8, 8, 8, 6, 4, 0] and s["vacation_days"] == 25
    assert s["vacation_carry"] == 3 and s["remind_start"] == "09:00" and not s["remind_end_on"]
    assert s["idle_min"] == 20 and not s["idle_on"] and s["remind_start_on"]
    cfg = load_config(tmp_path)
    assert cfg["week_target_min"] == [480, 480, 480, 480, 360, 240, 0] and cfg["target_min"] == 480
    assert c.store.week_targets[5].total_seconds() == 4 * 3600
    c.save_settings({**FORM, "week_target_h": wk})
    assert c.store.week_targets[4].total_seconds() == 6 * 3600
    # fără week_target_h, target_h schimbă L-V și păstrează S/D
    c.save_settings({**FORM, "target_h": 7})
    assert c.cfg["week_target_min"] == [420] * 5 + [240, 0]


@pytest.mark.parametrize("bad", [dict(week_target_h=[8] * 6), dict(week_target_h=[8, 8, 8, 8, 8, 25, 0]),
                                 dict(week_target_h=[8, 8, 8, 8, 8, -1, 0]),
                                 dict(vacation_days=61), dict(vacation_carry=-1),
                                 dict(remind_start="8:30"), dict(remind_end="24:00"),
                                 dict(idle_min=0), dict(idle_min=241)])
def test_save_settings_rejects_invalid_new(tmp_path, bad):
    c = make(tmp_path, None)
    before = dict(c.cfg)
    assert not c.save_settings({**FORM, **bad})["ok"] and c.cfg == before


def test_friday_target_in_controller(tmp_path):
    c = make(tmp_path, None, now=datetime(2026, 11, 28, 9, 0))
    c.save_settings({**FORM, "week_target_h": [8, 8, 8, 8, 6, 0, 0]})
    c.add_event("2026-11-27T08:00:00", WORK)
    c.add_event("2026-11-27T14:30:00", REST)
    d = next(x for x in c.month(2026, 11)["days"] if x["iso"] == "2026-11-27")
    assert d["diff_s"] == 0 and d["target_s"] == 6 * 3600


def test_month_lock(tmp_path):
    c = make(tmp_path, None, now=datetime(2026, 11, 26, 9, 0))
    assert c.add_event("2026-11-25T08:00:00", WORK)["ok"]
    assert c.lock_month(2026, 11) == {"ok": True}
    assert c.month(2026, 11)["locked"] and not c.month(2026, 10)["locked"]
    assert load_config(tmp_path)["locked_months"] == ["2026-11"]
    err = "Luna 11.2026 e închisă. Redeschide-o din Bilanț."
    assert c.add_event("2026-11-25T16:00:00", REST) == {"ok": False, "error": err}
    assert c.delete_event("2026-11-25T08:00:00") == {"ok": False, "error": err}
    assert c.set_day_off("2026-11-24", "CONCEDIU") == {"ok": False, "error": err}
    assert len(c.store.events) == 1 and c.store.days_off == {}
    assert c.toggle()["ok"]                              # comutarea curentă nu e blocată
    assert c.add_event("2026-10-05T08:00:00", WORK)["ok"]
    assert c.unlock_month(2026, 11) == {"ok": True}
    assert c.add_event("2026-11-25T16:00:00", REST)["ok"]
    assert not c.month(2026, 11)["locked"]


def test_due_reminders(tmp_path):
    c = make(tmp_path, None)
    at = lambda h, m: datetime(2026, 11, 25, h, m)
    assert c.due_reminders(at(8, 29)) == []
    assert c.due_reminders(at(8, 30)) == ["start"]
    assert c.due_reminders(datetime(2026, 11, 28, 9, 0)) == []      # sâmbătă
    assert c.due_reminders(datetime(2026, 11, 30, 9, 0)) == []      # sărbătoare
    c.add_event("2026-11-25T08:00:00", WORK)
    assert c.due_reminders(at(12, 59)) == []
    assert c.due_reminders(at(13, 0)) == ["break"]                   # pauză neluată
    assert c.due_reminders(at(16, 45)) == ["end", "break"]
    c.add_event("2026-11-25T12:00:00", REST)
    assert c.due_reminders(at(17, 0)) == []
    c.add_event("2026-11-25T12:30:00", WORK)
    c.cfg["remind_end_on"] = False
    assert c.due_reminders(at(17, 0)) == []
    c.cfg["remind_end_on"] = True
    c.cfg["remind_start_on"] = False
    c.store.events.clear()
    assert c.due_reminders(at(9, 0)) == []


def test_schedule_note_backup_week_left(tmp_path):
    c = make(tmp_path, None, now=datetime(2026, 11, 25, 12, 0))     # miercuri
    c.add_event("2026-11-25T08:00:00", WORK)
    st = c.state()
    assert st["schedule"] == "08:00–16:30" and st["schedule_detail"] == "8h lucru + 30 min pauză"
    assert st["est"] == "16:30" and not st["break_taken"]
    assert c.set_note("2026-11-25", "  deplasare  ") == {"ok": True}
    assert c.day("2026-11-25")["note"] == "deplasare"
    assert Store(tmp_path).load().notes[date(2026, 11, 25)] == "deplasare"
    assert (tmp_path / "backup" / "zilnic" / "2026-11-25").is_dir()
    assert c.save_settings({**FORM, "employee_name": "  Ion   Popescu "})["ok"]
    assert c.state()["employee"] == "Ion Popescu" and c.report_data(2026, 11)["employee"] == "Ion Popescu"
    p = tmp_path / "x.csv"
    assert c.export_csv(2026, 11, str(p))["ok"] and p.read_text(encoding="utf-8-sig").startswith("Angajat;Ion Popescu")
    st = c.state()
    assert st["total_prev"] == "-6:00" or st["total_prev"] == "+0:00"   # azi nu intră în „până ieri”
    assert st["total"] != st["total_prev"]
    d = c.dashboard()
    assert d["week_full"] == "40:00" and d["week_left"] == "36:00" and not d["week_done"]


def test_first_run_setup_and_old_key_migration(tmp_path):
    import json
    (tmp_path / "config.json").write_text(json.dumps({"opening_balance_min": -360, "url": "https://x.ro/a"}))
    cfg = load_config(tmp_path)                      # cheia veche se redenumește, config folosit = fără bun venit
    assert cfg["carry_in_min"] == -360 and "opening_balance_min" not in cfg and cfg["setup_done"]
    (tmp_path / "n").mkdir()
    fresh = load_config(tmp_path / "n")
    assert not fresh["setup_done"] and fresh["carry_in_min"] == 0
    c = Controller(tmp_path / "n", fresh, lambda: "WORKING", clock=lambda: datetime(2026, 11, 25, 9, 0))
    assert not c.settings()["setup_done"]
    assert not c.finish_setup("", 0)["ok"]                          # fără curl nu se poate ponta
    assert not c.finish_setup("nu e curl", 0)["ok"] and not c.finish_setup("curl https://x.ro/a", "abc")["ok"]
    assert not c.finish_setup("curl https://x.ro/a", 0, 99)["ok"]    # concediu: 0..60
    r = c.finish_setup("curl -X POST https://x.ro/a", -375, 25)     # 6h15 de recuperat, 25 zile concediu
    assert r["ok"] and r["settings"]["setup_done"] and r["settings"]["carry_in_min"] == -375
    assert r["settings"]["vacation_days"] == 25
    assert c.cfg["start_date"] == "2026-11-25" and load_config(tmp_path / "n")["setup_done"]
    assert c.state()["total_prev"] == "-6:15"          # orele de la început, fără ziua de azi
    assert c.state()["total_prev_min"] == -375 and c.month(2026, 11)["final_min"] < 0
    # „Sar peste": fără concediu/ore date => 21 de zile și 0 ore
    (tmp_path / "s").mkdir()
    sk = Controller(tmp_path / "s", load_config(tmp_path / "s"), lambda: "WORKING", clock=lambda: datetime(2026, 11, 25, 9, 0))
    r = sk.finish_setup("curl https://x.ro/a", None, None)
    assert r["ok"] and r["settings"]["vacation_days"] == 21 and r["settings"]["carry_in_min"] == 0


def test_setup_vacation_left_and_test_mode(tmp_path):
    def fresh(name):
        (tmp_path / name).mkdir()
        return Controller(tmp_path / name, load_config(tmp_path / name), lambda: "WORKING",
                          clock=lambda: datetime(2026, 11, 25, 9, 0))
    c = fresh("a")
    assert not c.finish_setup("", 0)["ok"]                                  # fără curl și fără mod test: nu
    # „câte zile mai ai acum” = disponibile AZI (25.11: 18,9 acumulate din 21) → folosite = 18,9 − 15 ≈ 4
    r = c.finish_setup("", 0, 21, 15, test_mode=True)
    assert r["ok"] and r["settings"]["setup_done"] and c.dry_run
    v = c.dashboard()["vacation"]
    assert (v["entitled"], v["used"], v["available_now"], v["year_end"]) == (21, 4, 14.9, 17)
    c2 = fresh("b")                                                          # disponibile > acumulate = zile reportate
    assert c2.finish_setup("curl https://x.ro/a", 0, 21, 25)["ok"]
    v = c2.dashboard()["vacation"]
    assert (v["carried"], v["used"], v["available_now"], v["year_end"]) == (6, 0, 24.9, 27)
    c3 = fresh("c")                                                          # necompletat: nimic luat, nimic reportat
    assert c3.finish_setup("curl https://x.ro/a", None)["ok"] and c3.dashboard()["vacation"]["year_end"] == 21
    assert not fresh("d").finish_setup("curl https://x.ro/a", 0, 21, 500)["ok"]
    c5 = fresh("e")                                                          # „Pornește odată cu Windows” din asistent
    assert c5.finish_setup("curl https://x.ro/a", 0, None, None, False, True)["settings"]["autostart"] is True
    c6 = fresh("f")                                                          # neatins (None) = rămâne setarea implicită
    assert c6.finish_setup("curl https://x.ro/a", 0)["settings"]["autostart"] is False
    assert c.save_settings({**FORM, "vacation_used_before": 3})["ok"] and c.dashboard()["vacation"]["used"] == 3


def test_prior_hours_138_of_144(tmp_path):
    """138:00 lucrate din 144:00 până pe 25 nov inclusiv = −6:00, fără dublă numărare a zilei de 25."""
    cfg = {**DEFAULT_CONFIG, "dry_run": True, "start_date": "2026-01-01", "carry_in_min": 0}
    c = Controller(tmp_path, cfg, None, clock=lambda: datetime(2026, 11, 26, 10, 0))
    for t, k in [("08:24:03", WORK), ("14:31:54", REST), ("15:04:57", WORK), ("15:32:58", REST), ("15:35:03", WORK),
                 ("15:37:21", REST), ("15:39:58", WORK), ("15:49:29", REST), ("15:52:35", WORK), ("16:31:31", REST)]:
        c.add_event(f"2026-11-25T{t}", k)                           # 7:26:37 lucrate pe 25 nov
    assert c.fill_prior_even(2026, 10)["ok"]
    assert c.prior_suggest("2026-11", "2026-11-24")["target_min"] == 17 * 8 * 60
    # 138:00:00 − 7:26:37 (ziua de 25 din aplicație) = 130:33:23; ținta din calendar: 136:00
    assert c.set_prior("2026-11", "2026-11-24", 130 * 60 + 33 + 23 / 60)["ok"]   # 138:00 − 7:26:37 (pauza 40:51 > 30 min → se scade întreagă)
    assert c.state()["total_prev"] == "-6:00" and c.state()["total_prev_min"] == -360
    m = c.month(2026, 11)
    assert m["prior"]["until_label"] == "24.11" and m["prior"]["worked"] == "130:33" and m["prior"]["target"] == "136:00"
    assert m["worked"] == "138:00" and m["target"] == "144:00"       # 138 din 144 până pe 25; ziua de azi (neterminată) nu intră
    nov24 = next(d for d in m["days"] if d["iso"] == "2026-11-24")
    assert nov24["kind"] == "prior" and not nov24["missing"] and nov24["diff"] == ""
    y = c.year(2026)
    assert y["prior"][5]["diff_s"] == 0 and y["prior"][11]["diff_min"] in (-326, -327)  # −5:26:37 pe zilele 2–24
    oct_ = c.month(2026, 10)
    assert oct_["worked"] == oct_["target"] and oct_["final_min"] == 0
    assert c.month(2026, 12)["carried_min"] == c.month(2026, 11)["final_min"]
    assert not c.set_prior("2026-11", "2026-10-31", 0)["ok"]                              # ziua nu e în luna aleasă
    assert c.delete_prior("2026-11")["ok"] and Store(tmp_path).load().prior.get("2026-11") is None
    assert "2026-10" in Store(tmp_path).load().prior                                       # salvat în prior.csv


def test_flexible_start_and_late(tmp_path):
    c = make(tmp_path, None, now=datetime(2026, 11, 25, 9, 5))
    c.add_event("2026-11-25T09:00:00", WORK)                         # exact 1h întârziere: încă ok
    st = c.state()
    assert st["schedule"] == "09:00–17:30" and st["est"] == "17:30" and not st["late_over"]
    assert "late" not in c.due_reminders(datetime(2026, 11, 25, 9, 5))
    c.store.events.clear()
    c.add_event("2026-11-25T09:20:00", WORK)
    c.clock = lambda: datetime(2026, 11, 25, 9, 30)
    st = c.state()
    assert st["late_min"] == 80 and st["late_over"] and "anunță" in st["schedule_detail"]
    assert "late" in c.due_reminders(datetime(2026, 11, 25, 9, 30))


def test_dashboard_and_year_and_report_data(tmp_path):
    c = make(tmp_path, None, now=datetime(2026, 11, 25, 17, 0))     # miercuri
    for day, extra in (("23", 0), ("24", 1)):
        c.add_event(f"2026-11-{day}T08:00:00", WORK)
        c.add_event(f"2026-11-{day}T12:00:00", REST)
        c.add_event(f"2026-11-{day}T12:30:00", WORK)
        c.add_event(f"2026-11-{day}T{16 + extra}:30:00", REST)
    c.set_day_off("2026-11-26", "CONCEDIU")
    c.add_event("2026-11-25T08:00:00", WORK)
    d = c.dashboard()
    assert [x["wd"] for x in d["week"]] == list(range(7))
    assert [x["iso"] for x in d["week"]][0] == "2026-11-23"
    mon, wed, thu = d["week"][0], d["week"][2], d["week"][3]
    assert mon["diff"] == "+0:00" and mon["diff_s"] == 0 and mon["worked"] == "8:00"
    assert wed["today"] and not wed["future"] and wed["worked_s"] == 9 * 3600
    assert thu["future"] and thu["diff"] == "" and thu["diff_s"] is None and thu["kind"] == "concediu"
    st = c.state()
    assert d["total"] == st["total"] and d["month_diff"] == st["month"]
    assert d["total_neg"] == st["total_neg"]
    assert d["week_worked"] == "17:00" and d["week_target"] == "16:00" and d["week_diff"] == "+1:00"   # doar zilele încheiate; azi (9h) nu intră
    assert d["vacation"]["planned"] == 1 and d["vacation"]["remaining"] == 20
    assert d["events_today"] == [{"time": "08:00:00", "kind": "WORK"}]
    import json
    json.dumps(d)
    y = c.year(2026)
    assert len(y["days"]) == 365 and y["days"][0]["iso"] == "2026-01-01"
    z = next(x for x in y["days"] if x["iso"] == "2026-11-24")
    assert z["has"] and z["diff_s"] == 3600 and z["target_s"] == 8 * 3600 and z["m"] == 11
    assert next(x for x in y["days"] if x["iso"] == "2026-12-01")["diff_s"] is None
    assert y["worked"] and y["diff"].startswith(("+", "-"))
    json.dumps(y)
    r = c.report_data(2026, 11)
    assert r["month_name_ro"] == "noiembrie 2026" and r["generated"] == "25.11.2026 17:00"
    assert len(r["days"]) == 30 and r["concediu"] == 1 and r["locked"] is False
    assert r["vacation"]["year"] == 2026 and "url" not in r
    assert set(r["days"][0]) == {"iso", "d", "wd", "kind", "arrival", "departure", "worked",
                                 "rested", "diff", "neg", "missing", "counted"}
    assert r["final"] == c.month(2026, 11)["final"]
    assert SECRET not in json.dumps(r)


def test_mark_idle_as_rest(tmp_path):
    c = make(tmp_path, None, now=datetime(2026, 11, 25, 12, 0))
    c.add_event("2026-11-25T08:00:00", WORK)
    before = c.day("2026-11-25")
    r = c.mark_idle_as_rest(datetime(2026, 11, 25, 10, 0, 0), datetime(2026, 11, 25, 10, 40, 0))
    assert r["ok"] and "Serverul nu a fost modificat" in r["note"]
    assert [(t.hour, t.minute, k) for t, k in c.store.events] == [
        (8, 0, WORK), (10, 0, REST), (10, 40, WORK)]
    st = c.state()
    # regula HR: pauza reală (și idle marcat ca pauză) se scade, minim 30 min → 40 min scad 40 min
    assert st["worked_s"] == 4 * 3600 - 40 * 60 and st["rested_s"] == 40 * 60
    assert before["worked"] == "4:00"     # azi, înainte de pauză: pauza neluată încă nu se scade
    assert not c.mark_idle_as_rest(datetime(2026, 11, 25, 11), datetime(2026, 11, 25, 11))["ok"]
    c.lock_month(2026, 11)
    assert not c.mark_idle_as_rest(datetime(2026, 11, 25, 11), datetime(2026, 11, 25, 11, 5))["ok"]
    assert len(c.store.events) == 3


def _srv(kind, w, r):
    return f"{kind}\n* Time worked: {w}\n* Time rested: {r}\n"


def test_external_pause_reconciled(tmp_path):
    # pauză făcută din script la 10:00; apăsat în aplicație la 10:05 -> serverul zice WORKING
    c = make(tmp_path, None, now=datetime(2026, 11, 25, 10, 5))
    c.add_event("2026-11-25T09:00:00", WORK)
    c._post = lambda: _srv("WORKING", "01:00:00", "00:05:00")
    r = c.toggle()
    assert r["ok"] and "pontare făcută din afara aplicației (pauză la 10:00)" in r["note"]
    assert [(t.strftime("%H:%M"), k) for t, k in c.store.events] == [("09:00", WORK), ("10:00", REST), ("10:05", WORK)]


def test_external_resume_reconciled(tmp_path):
    c = make(tmp_path, None, now=datetime(2026, 11, 25, 12, 20))
    c.add_event("2026-11-25T09:00:00", WORK)
    c.add_event("2026-11-25T12:00:00", REST)
    c._post = lambda: _srv("RESTING", "03:20:00", "00:00:00")      # lucrat 3:00 local + 20 min din script
    r = c.toggle()
    assert r["ok"]
    # delta 20 min → 12:00, dar limitat la ultimul eveniment + 1 s
    assert [(t.strftime("%H:%M:%S"), k) for t, k in c.store.events][-3:] == [("12:00:00", REST), ("12:00:01", WORK), ("12:20:00", REST)]


def test_no_times_no_insertion(tmp_path):
    c = make(tmp_path, None, now=datetime(2026, 11, 25, 10, 5))
    c.add_event("2026-11-25T09:00:00", WORK)
    c._post = lambda: "WORKING\n* User: Ion"
    assert c.toggle()["ok"] and len(c.store.events) == 2 and c.store.events[-1][1] == WORK
