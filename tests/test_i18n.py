"""Română / engleză: dicționare Python în pereche, tr(), set_lang (validare + salvare), sărbători în EN, mesaje, CSV."""
import tempfile
from datetime import date, datetime
from pathlib import Path

import i18n
from controller import Controller
from core import DEFAULT_CONFIG, REST, WORK, load_config, month_report, ro_holiday_names, report_csv, schedule_text, Store


def ctl(now=datetime(2026, 11, 25, 16, 30), **cfg):
    base = dict(DEFAULT_CONFIG, setup_done=True, dry_run=True, start_date="2026-11-25")
    folder = Path(tempfile.mkdtemp())
    return Controller(folder, {**base, **cfg}, post=None, clock=lambda: now)


def test_every_key_in_both_languages():
    assert set(i18n.RO) == set(i18n.EN)
    for k in i18n.RO:
        import re
        assert sorted(re.findall(r"\{(\w+)\}", i18n.RO[k])) == sorted(re.findall(r"\{(\w+)\}", i18n.EN[k])), k
        assert i18n.EN[k] != "" or k in ("u.of", "win.test") or i18n.RO[k] == "", k
    assert len(i18n.tr("wd.long", "en").split("|")) == 7 and len(i18n.tr("mon.long", "en").split("|")) == 12
    assert set(i18n.HOLIDAYS_EN) >= {"Vinerea Mare", "Paștele", "Rusaliile", "Sf. Andrei", "Ziua Națională", "Crăciunul"}


def test_tr_interpolation_and_fallback():
    assert i18n.tr("err.cooldown", "ro", t="1:05") == "Poți comuta din nou peste 1:05 (minim 2 minute între comutări)."
    assert i18n.tr("err.cooldown", "en", t="1:05") == "You can switch again in 1:05 (at least 2 minutes between switches)."
    assert i18n.tr("tray.quit", "xx") == "Ieșire"                 # limbă necunoscută = română
    assert i18n.tr("nu.exista", "en") == "nu.exista"              # cheie lipsă = cheia
    assert i18n.tr("sched.detail", "en", work="8h", brk=30) == "8h work + 30 min break"
    assert i18n.dur(-338, "ro") == "5 ore și 38 de minute" and i18n.dur(-338, "en") == "5 hours and 38 minutes"
    assert i18n.dur(61, "en") == "1 hour and 1 minute" and i18n.dur(0, "en") == "0 minutes"
    assert i18n.weekday(2, "en") == "Wednesday" and i18n.month_name(12, "ro") == "decembrie"


def test_default_lang_and_set_lang(tmp_path):
    assert DEFAULT_CONFIG["lang"] == "ro" and load_config(tmp_path)["lang"] == "ro"
    c = Controller(tmp_path, load_config(tmp_path), post=None, clock=lambda: datetime(2026, 11, 25, 9, 0), force_dry=True)
    assert c.state()["lang"] == "ro" and c.settings()["lang"] == "ro" and c.state()["next_label"] == "Începe lucrul"
    r = c.set_lang("en")
    assert r["ok"] and r["lang"] == "en" and r["state"]["lang"] == "en"
    assert load_config(tmp_path)["lang"] == "en"                                    # salvat imediat în config.json
    assert c.state()["next_label"] == "Start work" and c.state()["label"] == "Outside working hours"
    c.add_event("2026-11-25T08:00:00", WORK)
    assert c.state()["label"] == "WORKING"
    c.add_event("2026-11-25T08:30:00", REST)
    assert c.state()["label"] == "ON BREAK"
    c.set_lang("ro")
    assert c.state()["label"] == "PAUZĂ"
    c.add_event("2026-11-25T08:40:00", WORK)
    assert c.state()["label"] == "LUCREZI"
    c.set_lang("en")
    bad = c.set_lang("fr")
    assert not bad["ok"] and load_config(tmp_path)["lang"] == "en"
    assert not c.set_lang(None)["ok"] and not c.set_lang("EN")["ok"]
    assert c.set_lang("ro")["ok"] and load_config(tmp_path)["lang"] == "ro"


def test_save_settings_validates_lang(tmp_path):
    c = ctl()
    p = {"week_target_h": [8, 8, 8, 8, 8, 0, 0], "break_min": "30", "carry_in_min": 0, "popup_repeat_min": "10",
         "autostart": False, "pause_popup": True, "dry_run": True}
    assert not c.save_settings({**p, "lang": "de"})["ok"]
    r = c.save_settings({**p, "lang": "en"})
    assert r["ok"] and r["settings"]["lang"] == "en" and c.cfg["lang"] == "en"
    assert c.save_settings(p)["ok"] and c.cfg["lang"] == "en"                       # fără cheie: rămâne


def test_holiday_names_english():
    ro, en = ro_holiday_names(2026), ro_holiday_names(2026, "en")
    assert set(ro) == set(en)
    assert ro[date(2026, 4, 10)] == "Vinerea Mare" and en[date(2026, 4, 10)] == "Good Friday"
    assert en[date(2026, 4, 13)] == "Orthodox Easter" and en[date(2026, 11, 30)] == "St. Andrew's Day"
    assert en[date(2026, 6, 1)] == "Children's Day · Pentecost" and en[date(2026, 12, 1)] == "National Day"
    assert en[date(2026, 12, 25)] == "Christmas" and ro_holiday_names(2026, "ro") == ro


def test_messages_in_english():
    c = ctl(datetime(2026, 11, 27, 16, 40), lang="en", start_date="2026-11-27")                                  # vineri; 30.11 + 1.12 libere
    for t, k in [("08:00", WORK), ("12:00", REST), ("12:30", WORK)]:
        c.add_event(f"2026-11-27T{t}:00", k)
    r = c.toggle()
    m = r["end_of_day"]
    assert m.startswith("Enjoy the days off (St. Andrew's Day, National Day)! See you on Wednesday, 2 December.")
    assert "Today: 8:10 worked (+0:10)." in m and m.endswith("You have 10 minutes extra.")
    c.cfg["lang"] = "ro"
    assert c.end_of_day_message(datetime(2026, 11, 27, 16, 40)).startswith("Zile libere plăcute (Sf. Andrei, Ziua Națională)!")
    # „Ai făcut cele 8 ore”, pauza și eroarea de comutare
    c2 = ctl(datetime(2026, 11, 25, 16, 30), lang="en")
    for t, k in [("08:00", WORK), ("12:00", REST), ("12:30", WORK)]:
        c2.add_event(f"2026-11-25T{t}:00", k)
    assert c2.done_message(datetime(2026, 11, 25, 16, 30)).startswith("You've done your 8 hours today ✓ Break 0:30.")
    assert c2.break_left_text(datetime(2026, 11, 25, 16, 30)).startswith("You still have ")
    assert c2._balance_text(-338) == "You need to make up 5 hours and 38 minutes."
    assert c2.add_event("nu-e-data", WORK)["error"] == "Invalid date/time."
    assert c2.set_day_off("2026-11-26", "XX")["error"] == "Invalid day or type."
    c2.cfg["lang"] = "ro"
    assert c2.add_event("nu-e-data", WORK)["error"] == "Dată/oră invalidă."


def test_day_off_and_schedule_labels_english():
    c = ctl(datetime(2026, 11, 30, 10, 0), lang="en", start_date="2026-11-30")
    assert c.state()["day_off"] == "Public holiday · St. Andrew's Day"
    c.cfg["lang"] = "ro"
    assert c.state()["day_off"] == "Sărbătoare legală · Sf. Andrei"
    assert schedule_text("08:00", __import__("datetime").timedelta(hours=8), __import__("datetime").timedelta(minutes=30), "en") == ("08:00–16:30", "8h work + 30 min break")
    assert schedule_text("08:00", __import__("datetime").timedelta(hours=8), __import__("datetime").timedelta(minutes=30)) == ("08:00–16:30", "8h lucru + 30 min pauză")


def test_month_and_report_data_follow_language():
    c = ctl(datetime(2026, 12, 3, 12, 0), lang="en", start_date="2026-12-01")
    days = {d["iso"]: d for d in c.month(2026, 12)["days"]}
    assert days["2026-12-01"]["holiday_name"] == "National Day"
    rd = c.report_data(2026, 12)
    assert rd["lang"] == "en" and rd["month_name"] == "December 2026" and rd["month_name_ro"] == "decembrie 2026"
    c.cfg["lang"] = "ro"
    assert c.month(2026, 12)["days"][0]["holiday_name"] == "Ziua Națională" and c.report_data(2026, 12)["month_name"] == "decembrie 2026"


def test_csv_headers_english(tmp_path):
    s = Store(tmp_path).load()
    now = datetime(2026, 11, 3, 7)
    r = month_report(s, 2026, 11, now, date(2026, 11, 2))
    en = report_csv(r, "Ion", "en")
    assert en.startswith("Employee;Ion") and "Date;Type;Arrival;Departure;Worked;Break;Target;Difference" in en and "Hours worked;" in en
    ro = report_csv(r, "Ion")
    assert ro.startswith("Angajat;Ion") and "Data;Tip;Sosire;Plecare;Lucrat;Pauză;Țintă;Diferență" in ro and "Total ore +/−;" in ro


def test_curl_errors_translated():
    c = ctl(lang="en")
    assert c.analyze_curl("")["error"] == "The curl command is empty."
    c.cfg["lang"] = "ro"
    assert c.analyze_curl("")["error"] == "Comanda curl e goală."
    assert c.analyze_curl("curl -X POST")["error"] == "Nu am găsit un URL http(s) în comanda curl."


def test_update_service_messages_english(tmp_path):
    from update_service import UpdateService
    c = ctl(lang="en")
    svc = UpdateService(c, install_dir=lambda: None, version="1.0.0")
    assert svc.status()["message"] == "Available only in the installed app."
    c.cfg["lang"] = "ro"
    assert svc.status()["message"] == "Disponibil doar în aplicația instalată."
    assert svc._fail_text("Actualizarea a eșuat: boom") == "Actualizarea a eșuat: boom"
    c.cfg["lang"] = "en"
    assert svc._fail_text("Actualizarea a eșuat: boom") == "The update failed: boom"
