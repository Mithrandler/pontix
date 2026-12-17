"""Controller: legătura dintre UI și core. Fără pywebview/pystray, deci testabil.

Toate metodele publice întorc dicționare simple (JSON) pentru JavaScript.
URL-ul de pontaj conține un token: nu apare niciodată în UI, mesaje sau loguri
(în UI se afișează doar varianta mascată).
"""
from __future__ import annotations

import re
import threading
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable

import datadir
from i18n import LANGS, dur as _dur_text, month_name, norm_lang, tr, weekday

NOTIFY_STYLES = ("pontix", "windows", "off")      # cum apar notificările: cardul Pontix / Windows / deloc
from version import APP, VERSION
from core import (REST, WORK, DAY_OFF_KINDS, TARGET, CurlError, Store, balance, day_cell,
                  day_segments, default_start, default_week_targets, vacation_summary, estimated_departure, fmt, fmt_hm, load_config, mask_url,
                  Prior, month_report, parse_curl, parse_server_state, parse_server_times, parse_server_user,
                  reconcile_external, report_csv, save_config, schedule_text, summarize_day, ro_holiday_names, vacation_accrued)

LABELS = {WORK: "WORKING", REST: "RESTING"}      # valorile serverului (afișarea: Controller.label(), tradusă)
_AUTO = object()      # „construiește POST-ul din config"
MONTHS_RO = ["ianuarie", "februarie", "martie", "aprilie", "mai", "iunie", "iulie", "august",
             "septembrie", "octombrie", "noiembrie", "decembrie"]
_HHMM = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")


def _hhmm(s: str) -> tuple[int, int]:
    m = _HHMM.match(s or "")
    if not m:
        raise ValueError(s)
    return int(m.group(1)), int(m.group(2))


def _secs(td: timedelta) -> int:
    return int(td.total_seconds())


def _mins(td: timedelta) -> int:
    """Minute întregi cu semn, rotunjite spre zero (la fel ca fmt_hm)."""
    return int(td.total_seconds() / 60)


def _midnight_secs(t: datetime) -> int:
    return t.hour * 3600 + t.minute * 60 + t.second


_OS_CERTS = False


def use_os_certificates() -> bool:
    """HTTPS verificat cu certificatele din Windows (ca browserul), nu doar cu lista din `certifi`.
    Necesar când antivirusul (ex. Norton Web/Mail Shield) sau un proxy de firmă re-semnează conexiunea:
    Windows are încredere în certificatul lor, `certifi` nu („SSLError”). Verificarea rămâne activă.
    Fără pachetul `truststore` → comportamentul vechi."""
    global _OS_CERTS
    if not _OS_CERTS:
        try:
            import truststore
            truststore.inject_into_ssl()
            _OS_CERTS = True
        except Exception:      # pachet lipsă / sistem nesuportat: rămâne certifi
            return False
    return True


class Controller:
    def __init__(self, folder: Path, cfg: dict, post=_AUTO,
                 clock: Callable[[], datetime] = datetime.now, force_dry: bool = False) -> None:
        """post: _AUTO = POST real construit din config (url, metodă, headere, corp);
        o funcție fără argumente care întoarce corpul răspunsului (teste);
        None = dry-run (nu se trimite nimic)."""
        self.folder, self.cfg, self._post, self.clock = folder, cfg, post, clock
        self.force_dry = force_dry
        self.lock = threading.RLock()
        self.store = Store(folder).load()
        self._backup_day = None
        self._apply_cfg()
        try:    # răspunsul salvat la ultima pontare poate conține numele
            self._learn_name((folder / "last_response.txt").read_text(encoding="utf-8"))
        except OSError:
            pass
        self.backup_daily()

    # ---- limbă ----
    @property
    def lang(self) -> str:
        return norm_lang(self.cfg.get("lang"))

    def _t(self, key: str, **kw) -> str:
        return tr(key, self.lang, **kw)

    def label(self, st) -> str:
        return self._t({WORK: "label.working", REST: "label.resting"}[st]) if st else self._t("label.none")

    def _curl_err(self, e: CurlError) -> str:
        return self._t(e.key) if getattr(e, "key", "") else str(e)

    def set_lang(self, code) -> dict:
        """Salvează limba ("ro" | "en") imediat; întoarce și starea, ca UI să se repicte fără repornire."""
        if code not in LANGS:
            return {"ok": False, "error": self._t("err.lang")}
        with self.lock:
            self.cfg["lang"] = code
            save_config(self.folder, self.cfg)
        return {"ok": True, "lang": code, "state": self.state()}

    def _late_min(self, now: datetime, arrival: datetime | None) -> int:
        """Minute de întârziere față de începutul programului (sosirea, sau acum dacă n-ai pontat încă)."""
        h, m = _hhmm(self.cfg.get("work_start", "08:00"))
        ref = arrival or now
        return max(0, int((ref - ref.replace(hour=h, minute=m, second=0, microsecond=0)).total_seconds() // 60))

    def backup_daily(self) -> None:
        """Backup rotit (6 zilnice, a 7-a săptămânală, ultimele 4 săptămânale); fără config.json (are tokenul)."""
        today = self.clock().date()
        self._backup_day = today
        try:
            datadir.rotate_backup(self.folder, today)
        except OSError:
            pass

    # ---- config ----
    def _apply_cfg(self) -> None:
        base = timedelta(minutes=int(self.cfg["target_min"]))
        wk = self.cfg.get("week_target_min")
        if isinstance(wk, (list, tuple)) and len(wk) == 7:
            self.store.week_targets = [timedelta(minutes=int(x)) for x in wk]
        else:
            self.store.week_targets = default_week_targets(base)
        self.break_td = timedelta(minutes=int(self.cfg["break_min"]))
        self.store.break_td = self.break_td

    @property
    def dry_run(self) -> bool:
        return self.force_dry or self._post is None or bool(self.cfg.get("dry_run"))

    @property
    def configured(self) -> bool:
        return self._post is not _AUTO or bool(self.cfg.get("url")) or self.dry_run

    def _send(self) -> str:
        import requests
        use_os_certificates()
        c = self.cfg
        r = requests.request(c.get("method") or "POST", c["url"], headers=c.get("headers") or {},
                             data=(c.get("body") or "").encode("utf-8") or None, timeout=15)
        r.raise_for_status()
        return r.text

    def cooldown_s(self, now: datetime) -> int:
        """Secunde rămase până se poate comuta din nou (serverul cere ≥ 2 minute între comutări)."""
        # reperul: ultima comutare salvată SAU ultima încercare fără răspuns valid (gol / „0” / fără internet),
        # ca să nu se poată apăsa din nou imediat după un răspuns gol (decis 16.12, cazul colegului la primul setup)
        marks = [self.store.events[-1][0]] if self.store.events else []
        try:
            if self.cfg.get("refused_at"):
                marks.append(datetime.fromisoformat(self.cfg["refused_at"]))
        except (TypeError, ValueError):
            pass
        if not marks:
            return 0
        # +5 s: cererea mai are drum până la server, care măsoară cele 2 minute la primirea ei
        wait = int(self.cfg.get("switch_cooldown_s", 120)) + 5
        passed = (now - max(marks)).total_seconds()
        return max(0, int(wait - passed + 0.999)) if 0 <= passed < wait else 0

    def _mark_refused(self, now: datetime) -> None:
        """Răspuns fără stare sau eroare de rețea: butonul se blochează 2 minute (reținut și după repornire)."""
        self.cfg["refused_at"] = now.isoformat(timespec="seconds")
        save_config(self.folder, self.cfg)

    def _check_server_reset(self, now: datetime, server_worked: timedelta) -> str:
        """Serverul arată „lucrat 0:00” deși în Pontix ai lucrat azi: a doua oară în aceeași zi = serverul s-a resetat.
        Orele din Pontix rămân; ziua se marchează (Calendar) și întoarce mesajul o singură dată pe zi."""
        if server_worked >= timedelta(minutes=1):
            return ""
        if summarize_day(self.store, now.date(), now).work_raw < timedelta(minutes=10):   # timp efectiv lucrat (fără pauza inclusă)
            return ""                                  # începutul zilei: 0:00 e normal
        day = now.date().isoformat()
        z = self.cfg.get("srv_zero") if isinstance(self.cfg.get("srv_zero"), dict) else {}
        n = (int(z.get("n", 0)) if z.get("day") == day else 0) + 1
        self.cfg["srv_zero"] = {"day": day, "n": n}
        if n >= 2:
            days = [x for x in (self.cfg.get("server_reset_days") or []) if x != day][-59:]
            self.cfg["server_reset_days"] = days + [day]
        save_config(self.folder, self.cfg)
        return self._once_per_day("reset_shown", now, self._t("ntf.server_reset")) if n >= 2 else ""

    def _start(self, now: datetime) -> date:
        return default_start(self.store, self.cfg["start_date"], now)

    def _carry_in(self) -> timedelta:
        return timedelta(minutes=self.cfg["carry_in_min"])

    # ---- stare curentă ----
    def state(self) -> dict:
        with self.lock:
            now = self.clock()
            if self._backup_day != now.date():      # aplicația rămâne pornită zile întregi în tray
                self.backup_daily()
            st = self.store.current_status(now)
            s = summarize_day(self.store, now.date(), now)
            est = estimated_departure(self.store, now, self.break_td)
            tgt = self.store.target_for(now.date()) if self.store.is_workday(now.date()) else timedelta()
            ws = self.cfg.get("work_start", "08:00")
            # începutul real: sosirea de azi (flexibil până la limita de întârziere), altfel ora standard
            start_txt = f"{s.arrival:%H:%M}" if s.arrival else ws
            sched, sched_d = schedule_text(start_txt, tgt, self.break_td, self.lang) if tgt else ("", "")
            late_min = self._late_min(now, s.arrival) if tgt else 0
            late_over = late_min > int(self.cfg.get("late_limit_min", 60))
            if tgt and late_min > 0:
                sched_d += self._t("sched.late", n=late_min) + (self._t("sched.late_warn") if late_over else "")
            start, carry_in = self._start(now), self._carry_in()
            month = month_report(self.store, now.year, now.month, now, start, carry_in)
            total = balance(self.store, start, now.date(), now, carry_in)
            # fără ziua de azi (încă neîncheiată): „de recuperat” real
            prev = balance(self.store, start, now.date() - timedelta(days=1), now, carry_in)
            # „live”: ziua de azi nu se scade cât e sub țintă (nu e încheiată), dar overtime-ul de azi se adaugă imediat
            over_min = max(0, _mins(s.diff))
            # „Până la ținta zilei”: muncă rămasă (fără pauză), ora la care o termini dacă lucrezi continuu și pauza încă neluată
            work_left = max(timedelta(), tgt - s.worked) if tgt else timedelta()
            eight_at = now + work_left if (tgt and st is not None and work_left > timedelta()) else None
            return {
                "total_prev": fmt_hm(prev, True), "total_prev_neg": prev < timedelta(),
                "total_prev_min": _mins(prev),
                "today_over_min": over_min, "total_live_min": _mins(prev) + over_min,
                # valori exacte, în secunde (pentru tooltip-urile „exact” din UI)
                "today_over_s": max(0, _secs(s.diff)), "total_prev_s": _secs(prev), "total_live_s": _secs(prev) + max(0, _secs(s.diff)),
                "status": st, "label": self.label(st), "dry_run": self.dry_run, "lang": self.lang,
                "frames": bool(self.cfg.get("frames", True)),
                "configured": self.configured,
                "worked": fmt(s.worked), "rested": fmt(s.rested),
                "worked_s": _secs(s.worked), "rested_s": _secs(s.rested),
                "target_s": _secs(self.store.target_for(now.date()) or self.store.target or TARGET),
                "break_s": _secs(self.break_td),
                "cooldown_s": self.cooldown_s(now),
                "rest_over": st == REST and s.rested > self.break_td,
                "pause_popup": bool(self.cfg["pause_popup"]),
                "popup_repeat_min": int(self.cfg["popup_repeat_min"]),
                "est": f"{est:%H:%M}" if est else "",
                "work_left_s": _secs(work_left), "pause_left_s": _secs(max(timedelta(), self.break_td - s.rested)),
                "eight_at_s": _midnight_secs(eight_at) if eight_at and eight_at.date() == now.date() else None,
                "schedule": sched, "schedule_detail": sched_d, "employee": self.cfg.get("employee_name", ""),
                "late_min": late_min, "late_over": late_over,
                "break_taken": s.rested >= self.break_td,
                "today": fmt(s.diff, True), "today_neg": s.diff < timedelta(),
                "month": fmt_hm(month.diff, True), "month_neg": month.diff < timedelta(),
                "total": fmt_hm(total, True), "total_neg": total < timedelta(),
                "next_label": self._t("next.pause" if st == WORK else "next.start"),
                # ținta reală de azi (0 în weekend / sărbători / concediu) și motivul, pentru ecranul Azi
                "today_target_s": _secs(tgt), "day_off": self._day_off_label(now.date()),
                "today_iso": now.date().isoformat(),
                # pentru bara zilei de pe ecranul Azi: intervalele de azi, ora curentă și plecarea estimată (secunde de la miezul nopții)
                "now_s": _midnight_secs(now), "est_s": _midnight_secs(est) if est and est.date() == now.date() else None,
                "segments": [{"s": _midnight_secs(x.start), "e": _midnight_secs(x.start) + _secs(x.end - x.start), "k": x.kind, "over": x.over}
                             for x in day_segments(self.store, now.date(), now, self.break_td)],
            }

    def _day_off_label(self, d: date) -> str:
        """De ce nu e zi lucrătoare: „Sf. Andrei” / „Concediu” / „Zi liberă” / „Weekend”; "" dacă e zi lucrătoare."""
        if self.store.is_workday(d):
            return ""
        hol = ro_holiday_names(d.year, self.lang).get(d)
        if hol:
            return self._t("dayoff.holiday", name=hol)
        off = self.store.days_off.get(d, "")
        if off == "CONCEDIU":
            return self._t("dayoff.concediu")
        if off == "LIBER":
            return self._t("dayoff.liber")
        if off == "LEGAL":
            return self._t("dayoff.legal")
        return self._t("dayoff.weekend") if d.weekday() >= 5 else self._t("dayoff.none")

    # ---- luni închise ----
    def _locked(self, d: date) -> bool:
        return f"{d.year:04d}-{d.month:02d}" in (self.cfg.get("locked_months") or [])

    def _lock_error(self, d: date) -> dict:
        return {"ok": False, "error": self._t("err.locked", m=f"{d.month:02d}", y=d.year)}

    def _set_lock(self, year: int, month: int, lock: bool) -> dict:
        key = f"{int(year):04d}-{int(month):02d}"
        with self.lock:
            cur = [x for x in (self.cfg.get("locked_months") or []) if x != key]
            if lock:
                cur.append(key)
            self.cfg["locked_months"] = sorted(cur)
            save_config(self.folder, self.cfg)
        return {"ok": True}

    def lock_month(self, year: int, month: int) -> dict:
        return self._set_lock(year, month, True)

    def unlock_month(self, year: int, month: int) -> dict:
        return self._set_lock(year, month, False)

    # ---- comutare ----
    def toggle(self) -> dict:
        with self.lock:
            if not self.configured:
                return {"ok": False, "need_setup": True, "error": self._t("err.need_setup")}
            now = self.clock().replace(microsecond=0)
            wait = self.cooldown_s(now)
            if wait:
                m, s = divmod(wait, 60)
                return {"ok": False, "cooldown_s": wait, "error": self._t("err.cooldown", t=f"{m}:{s:02d}")}
            local_kind = self.store.next_kind(now)
            kind, note, reset_msg = local_kind, "", ""
            if not self.dry_run:
                try:
                    body = self._post() if callable(self._post) else self._send()
                except Exception as e:  # mesaj fără URL/token
                    code = getattr(getattr(e, "response", None), "status_code", None)
                    detail = f"HTTP {code}" if code else type(e).__name__
                    self._mark_refused(now)
                    return {"ok": False, "cooldown_s": self.cooldown_s(now), "error": self._t("err.post", detail=detail)}
                self._save_response(body)       # ultimul răspuns al serverului, local, pentru diagnostic
                self._learn_name(body)
                server = parse_server_state(body)
                if server is None:
                    # ex. serverul răspunde „0" când refuză comutarea (sub 2 minute): nu scriem nimic
                    short = (body or "").strip()
                    seen = self._t("err.seen", x=short) if short and len(short) <= 40 and "\n" not in short \
                        and "http" not in short.lower() else ""
                    self._mark_refused(now)
                    return {"ok": False, "refused": True, "cooldown_s": self.cooldown_s(now),
                            "error": self._t("err.refused", seen=seen)}
                else:
                    kind = server
                    if server != local_kind:
                        note = self._t("note.server_state", state=self.label(server))
                    times = parse_server_times(body)
                    if server != local_kind and times:
                        # comutare făcută din afara aplicației (scriptul firmei): o adăugăm la ora dedusă din totalurile serverului
                        tx = reconcile_external(self.store, now, server, times, self.break_td)
                        if tx is not None:
                            self.store.add_event(tx, local_kind)
                            what = self._t("note.kind_rest" if local_kind == REST else "note.kind_work")
                            note = (note + " " if note else "") + self._t("note.server_synced", what=what, t=tx.strftime("%H:%M"))
                    if times:
                        note = (note + " " if note else "") + self._t("note.server_times", w=fmt(times[0]), r=fmt(times[1]))
                        reset_msg = self._check_server_reset(now, times[0])
            self.store.add_event(now, kind)
            r = {"ok": True, "note": note, "state": self.state()}
            if reset_msg:
                r["server_reset"] = reset_msg
            if kind == REST:
                eod = self._once_per_day("eod_shown", now, self.end_of_day_message(now))
                if eod:
                    r["end_of_day"] = eod
            return r

    def _once_per_day(self, key: str, now: datetime, msg: str) -> str:
        """Întoarce mesajul doar prima dată în ziua respectivă (ținut minte în config, rezistă la repornire)."""
        if not msg or self.cfg.get(key) == now.date().isoformat():
            return ""
        self.cfg[key] = now.date().isoformat()
        save_config(self.folder, self.cfg)
        return msg

    def take_over_messages(self, now: datetime) -> list[str]:
        """Notificări pentru overtime-ul de azi: la fiecare oră întreagă (+1 h, +2 h…) și „Ești la zi!” când totalul
        ajunge la 0 (doar dacă dimineața aveai de recuperat). Fiecare o singură dată (ținut minte în config)."""
        with self.lock:
            if not self.cfg.get("over_notify_on", True):
                return []
            day = now.date().isoformat()
            s = summarize_day(self.store, now.date(), now)
            prev = _mins(balance(self.store, self._start(now), now.date() - timedelta(days=1), now, self._carry_in()))
            over = max(0, _mins(s.diff))
            total, out = prev + over, []
            # ora FIXĂ a totalului: −5:01 → −5:00 („5 ore”), +0:59 → +1:00; treapta crește doar când overtime-ul o trece
            step = lambda t: -((-t + 59) // 60) if t < 0 else t // 60
            last = str(self.cfg.get("over_step", ""))
            last_step = int(last.split(":")[1]) if last.startswith(day + ":") else step(prev)
            if step(total) > last_step:
                self.cfg["over_step"] = f"{day}:{step(total)}"
                if total < 0:
                    out.append(self._t("notif.hour_more", d=self._d(total)))
                elif total > 0:
                    out.append(self._t("notif.extra", d=self._d(total)))
            elif not last.startswith(day + ":"):
                self.cfg["over_step"] = f"{day}:{last_step}"           # punctul de plecare al zilei (fără notificare)
                save_config(self.folder, self.cfg)
            if prev < 0 <= total and self.cfg.get("zero_shown") != day:
                self.cfg["zero_shown"] = day
                out.append(self._t("notif.zero"))
            if out:
                save_config(self.folder, self.cfg)
            return out

    def take_break_message(self, now: datetime) -> str:
        """„Mai ai 20 de minute de pauză.” — o singură dată pe zi, când ai lucrat break_warn_min (7 h) și pauza obligatorie
        nu e luată complet. "" în zile libere, dacă e dezactivat sau pauza e deja luată."""
        with self.lock:
            if not self.cfg.get("break_warn_on", True) or not self.store.is_workday(now.date()):
                return ""
            s = summarize_day(self.store, now.date(), now)
            if s.work_raw < timedelta(minutes=int(self.cfg.get("break_warn_min", 420))) or s.rested >= self.break_td:
                return ""
            left = -(-int((self.break_td - s.rested).total_seconds()) // 60)       # minute rămase, rotunjite în sus
            return self._once_per_day("break_warn_shown", now, self._t("notif.break_warn", d=self._d(left)))

    def break_left_text(self, now: datetime) -> str:
        """Textul memento-ului de la ora pauzei: câte minute din pauza obligatorie nu au fost luate încă."""
        with self.lock:
            s = summarize_day(self.store, now.date(), now)
            left = max(1, -(-int((self.break_td - s.rested).total_seconds()) // 60))
            return self._t("notif.break_left", d=self._d(left))

    def take_done_message(self, now: datetime) -> str:
        """„Ai făcut cele 8 ore” — o singură dată pe zi."""
        with self.lock:
            return self._once_per_day("done_shown", now, self.done_message(now))

    # ---- mesaje de final de zi / program gata ----
    @staticmethod
    def _ro_dur(minutes: int, lang: str = "ro") -> str:
        """Ca P.roDur din JS: „5 ore și 38 de minute”, „1 oră” (RO) / „5 hours and 38 minutes” (EN)."""
        return _dur_text(minutes, lang)

    def _d(self, minutes: int) -> str:
        return _dur_text(minutes, self.lang)

    def _balance_text(self, total_min: int) -> str:
        if total_min < 0:
            return self._t("bal.neg", d=self._d(total_min))
        if total_min > 0:
            return self._t("bal.pos", d=self._d(total_min))
        return self._t("bal.zero")

    def _farewell(self, today: date) -> str:
        """Salutul după ce urmează: concediu programat → „Concediu plăcut”, sărbători → zile libere,
        weekend → „Weekend plăcut”, altfel „Seară bună”."""
        gap, d = [], today + timedelta(days=1)
        while not self.store.is_workday(d) and len(gap) < 60:
            gap.append(d)
            d += timedelta(days=1)
        if not gap:
            return self._t("fw.evening")
        back = self._t("fw.back", wd=weekday(d.weekday(), self.lang), d=d.day, mon=month_name(d.month, self.lang))
        if any(self.store.days_off.get(x) == "CONCEDIU" for x in gap):
            return self._t("fw.vacation", back=back)
        hol = []
        for x in gap:
            n = ro_holiday_names(x.year, self.lang).get(x)
            if n and n not in hol:
                hol.append(n)
        if hol:
            return self._t("fw.holidays", hol=", ".join(hol), back=back)
        if any(self.store.days_off.get(x) in ("LIBER", "LEGAL") for x in gap):
            return self._t("fw.dayoff", back=back)
        return self._t("fw.weekend") if all(x.weekday() >= 5 for x in gap) else self._t("fw.days", back=back)

    def end_of_day_message(self, now: datetime) -> str:
        """Pauză după ce ai lucrat azi cel puțin end_day_min (7:45) = final de zi: bilanțul zilei + salut."""
        if not self.cfg.get("end_day_on", True):
            return ""
        s = summarize_day(self.store, now.date(), now)
        if s.worked < timedelta(minutes=int(self.cfg.get("end_day_min", 465))):
            return ""
        start, carry_in = self._start(now), self._carry_in()
        prev = balance(self.store, start, now.date() - timedelta(days=1), now, carry_in)
        today_diff = s.worked - s.target                      # ziua de azi, ca și cum s-ar încheia acum
        total = _mins(prev) + _mins(today_diff)               # din aceleași minute care se afișează (fără rest de secunde)
        dtxt = fmt_hm(today_diff, True) if abs(today_diff) >= timedelta(minutes=1) else self._t("eod.exact")
        return self._t("eod.msg", fw=self._farewell(now.date()), w=fmt_hm(s.worked), d=dtxt, bal=self._balance_text(total))

    def done_message(self, now: datetime) -> str:
        """Ținta zilei atinsă (ex. 8 h): mesajul notificării; "" dacă nu e cazul (zi liberă / încă nu)."""
        if not self.cfg.get("remind_done_on", True) or not self.store.is_workday(now.date()):
            return ""
        tgt = self.store.target_for(now.date())
        s = summarize_day(self.store, now.date(), now)
        if not tgt or s.worked < tgt:
            return ""
        brk = (self._t("done.break_ok", t=fmt_hm(s.rested)) if s.rested >= self.break_td
               else self._t("done.break_short", t=fmt_hm(s.rested), b=fmt_hm(self.break_td)))
        prev = balance(self.store, self._start(now), now.date() - timedelta(days=1), now, self._carry_in())
        rest = self._t("done.rest", d=self._d(_mins(prev))) if prev < timedelta() else ""
        h, m = divmod(_mins(tgt), 60)
        ore = self._t("done.hours", n=h if not m else fmt_hm(tgt))
        return self._t("done.msg", ore=ore, brk=brk, rest=rest)

    def _learn_name(self, body: str) -> None:
        """Dacă numele angajatului nu e completat, îl ia din răspunsul serverului."""
        name = parse_server_user(body)
        if name and not self.cfg.get("employee_name"):
            self.cfg["employee_name"] = name
            save_config(self.folder, self.cfg)

    def _save_response(self, body: str) -> None:
        try:
            (self.folder / "last_response.txt").write_text(body or "", encoding="utf-8")
        except OSError:
            pass

    # ---- setări ----
    def settings(self) -> dict:
        c = self.cfg
        return {
            "configured": self.configured, "has_url": bool(c.get("url")),
            "url_masked": mask_url(c.get("url", "")), "method": c.get("method") or "POST",
            "headers_n": len(c.get("headers") or {}), "has_body": bool(c.get("body")),
            "target_h": round(int(c["target_min"]) / 60, 2),
            "week_target_h": [round(t.total_seconds() / 3600, 2) for t in self.store.week_targets],
            "vacation_days": int(c["vacation_days_per_year"]),
            "vacation_carry": int(c["vacation_carryover_days"]),
            "vacation_used_before": int(c.get("vacation_used_before", 0))
            if int(c.get("vacation_used_before_year", 0)) == self.clock().year else 0,
            "remind_start_on": bool(c["remind_start_on"]), "remind_start": c["remind_start"],
            "remind_end_on": bool(c["remind_end_on"]), "remind_end": c["remind_end"],
            "idle_on": bool(c["idle_on"]), "idle_min": int(c["idle_min"]),
            "break_min": int(c["break_min"]), "work_start": c["work_start"],
            "employee_name": c.get("employee_name", ""), "setup_done": bool(c.get("setup_done")),
            "remind_break_on": bool(c["remind_break_on"]), "remind_break": c["remind_break"],
            "remind_done_on": bool(c.get("remind_done_on", True)), "end_day_on": bool(c.get("end_day_on", True)),
            "over_notify_on": bool(c.get("over_notify_on", True)), "break_warn_on": bool(c.get("break_warn_on", True)),
            "carry_in_min": int(c["carry_in_min"]), "start_date": c["start_date"],
            "autostart": bool(c["autostart"]), "pause_popup": bool(c["pause_popup"]), "hotkey_on": bool(c.get("hotkey_on", True)),
            "update_check": bool(c.get("update_check", True)), "version": VERSION, "app_name": APP,
            "frames": bool(c.get("frames", True)), "notify_style": c.get("notify_style", "pontix"),
            "popup_repeat_min": int(c["popup_repeat_min"]), "dry_run": bool(c["dry_run"]),
            "forced_dry": self.force_dry, "lang": self.lang,
        }

    def finish_setup(self, curl: str, carry_in_min, vacation_days=None, vacation_left=None,
                     test_mode: bool = False, autostart=None) -> dict:
        """Ecranul de bun venit: curl-ul (sau modul test, fără conexiune), zilele de concediu pe an
        (None = 21), câte zile mai ai acum (None = toate) și orele de la început (− de recuperat,
        + în plus; None/0 = niciuna). Data de start devine azi, dacă nu e setată."""
        try:
            minutes = int(carry_in_min or 0)
            if abs(minutes) > 100000:
                raise ValueError(minutes)
            vac = int(self.cfg["vacation_days_per_year"] if vacation_days in (None, "") else vacation_days)
            left = vac if vacation_left in (None, "") else int(vacation_left)
            if not 0 <= vac <= 60 or not 0 <= left <= 120:
                return {"ok": False, "error": self._t("err.vac_year")}
            # „câte zile mai ai acum” = disponibile AZI (cum le spune HR); concediul se acumulează lunar,
            # deci azi ai acumulat doar o parte din drept: folosite = acumulat − disponibile (restul = reportate)
            acc = vacation_accrued(vac, self.clock().year, self.clock().date())
            if vacation_left in (None, ""):
                used_before, carried = 0, 0                   # necompletat = n-ai luat nimic anul acesta
            else:
                used_before, carried = (int(round(acc - left)), 0) if left <= acc else (0, int(round(left - acc)))
            if carried > 60:
                return {"ok": False, "error": self._t("err.vac_left")}
            new = dict(self.cfg)
            curl = (curl or "").strip()
            if curl:
                new.update(parse_curl(curl))
            elif test_mode:
                new["dry_run"] = True          # fără conexiune: nu se trimite nimic către server
            elif not (self.cfg.get("url") or self.dry_run):
                return {"ok": False, "error": self._t("err.need_curl")}
        except CurlError as e:
            return {"ok": False, "error": self._curl_err(e)}
        except (ValueError, TypeError):
            return {"ok": False, "error": self._t("err.carry_num")}
        with self.lock:
            new["carry_in_min"] = minutes
            new.update(vacation_days_per_year=vac, vacation_carryover_days=carried,
                       vacation_used_before=used_before, vacation_used_before_year=self.clock().year)
            if not new.get("start_date"):
                new["start_date"] = self.clock().date().isoformat()
            new["setup_done"] = True
            if autostart is not None:                 # „Pornește odată cu Windows” din asistent
                new["autostart"] = bool(autostart)
            self.cfg = new
            save_config(self.folder, new)
            self._apply_cfg()
        return {"ok": True, "settings": self.settings(), "state": self.state()}

    def analyze_curl(self, text: str) -> dict:
        """Previzualizare fără salvare; fără URL complet în răspuns."""
        try:
            p = parse_curl(text)
        except CurlError as e:
            return {"ok": False, "error": self._curl_err(e)}
        return {"ok": True, "method": p["method"], "url_masked": mask_url(p["url"]),
                "headers_n": len(p["headers"]), "has_body": bool(p["body"])}

    def save_settings(self, p: dict) -> dict:
        try:
            new = dict(self.cfg)
            curl = (p.get("curl") or "").strip()
            if curl:
                new.update(parse_curl(curl))
            week = p.get("week_target_h")
            if week is not None:
                if not isinstance(week, (list, tuple)) or len(week) != 7:
                    raise ValueError("week")
                wk_min = [int(round(float(x) * 60)) for x in week]
                if any(not 0 <= m <= 24 * 60 for m in wk_min):
                    return {"ok": False, "error": self._t("err.week_day")}
                target_min = wk_min[0]
                new["week_target_min"] = wk_min
            else:
                target_min = int(round(float(p["target_h"]) * 60))
                if not 60 <= target_min <= 24 * 60:
                    return {"ok": False, "error": self._t("err.target")}
                wk = new.get("week_target_min")
                if isinstance(wk, (list, tuple)) and len(wk) == 7:   # L-V urmează ținta, S/D rămân
                    new["week_target_min"] = [target_min] * 5 + [int(wk[5]), int(wk[6])]
            vac = int(p.get("vacation_days", new["vacation_days_per_year"]))
            carry = int(p.get("vacation_carry", new["vacation_carryover_days"]))
            before = int(p.get("vacation_used_before", self.settings()["vacation_used_before"]) or 0)
            if not 0 <= vac <= 60 or not 0 <= carry <= 60 or not 0 <= before <= 60:
                return {"ok": False, "error": self._t("err.vac60")}
            new.update(vacation_used_before=before, vacation_used_before_year=self.clock().year)
            rs, re_ = p.get("remind_start", new["remind_start"]), p.get("remind_end", new["remind_end"])
            _hhmm(rs), _hhmm(re_)
            new["employee_name"] = " ".join(str(p.get("employee_name", new.get("employee_name", ""))).split())[:80]
            ws, rb = p.get("work_start", new["work_start"]), p.get("remind_break", new["remind_break"])
            _hhmm(ws), _hhmm(rb)
            new.update(work_start=ws, remind_break=rb,
                       remind_break_on=bool(p.get("remind_break_on", new["remind_break_on"])),
                       remind_done_on=bool(p.get("remind_done_on", new.get("remind_done_on", True))),
                       end_day_on=bool(p.get("end_day_on", new.get("end_day_on", True))),
                       over_notify_on=bool(p.get("over_notify_on", new.get("over_notify_on", True))),
                       break_warn_on=bool(p.get("break_warn_on", new.get("break_warn_on", True))))
            idle_min = int(p.get("idle_min", new["idle_min"]))
            if not 1 <= idle_min <= 240:
                return {"ok": False, "error": self._t("err.idle")}
            new.update(vacation_days_per_year=vac, vacation_carryover_days=carry,
                       remind_start=rs, remind_end=re_, idle_min=idle_min,
                       remind_start_on=bool(p.get("remind_start_on", new["remind_start_on"])),
                       remind_end_on=bool(p.get("remind_end_on", new["remind_end_on"])),
                       idle_on=bool(p.get("idle_on", new["idle_on"])))
            break_min = int(p["break_min"])
            repeat = int(p["popup_repeat_min"])
            if not 0 <= break_min <= 240:
                return {"ok": False, "error": self._t("err.break")}
            if not 1 <= repeat <= 120:
                return {"ok": False, "error": self._t("err.repeat")}
            start = (p.get("start_date") or "").strip()
            if start:
                date.fromisoformat(start)
            lang = p.get("lang", new.get("lang", "ro"))
            if lang not in LANGS:
                return {"ok": False, "error": self._t("err.lang")}
            new["lang"] = lang
            ns = p.get("notify_style", new.get("notify_style", "pontix"))
            if ns not in NOTIFY_STYLES:
                raise ValueError(ns)
            new["notify_style"] = ns
            new.update(target_min=target_min, break_min=break_min, popup_repeat_min=repeat,
                       carry_in_min=int(p["carry_in_min"]), start_date=start,
                       autostart=bool(p["autostart"]), pause_popup=bool(p["pause_popup"]), hotkey_on=bool(p.get("hotkey_on", new.get("hotkey_on", True))),
                       update_check=bool(p.get("update_check", new.get("update_check", True))),
                       frames=bool(p.get("frames", new.get("frames", True))),
                       dry_run=bool(p["dry_run"]))
        except CurlError as e:
            return {"ok": False, "error": self._curl_err(e)}
        except (KeyError, ValueError, TypeError):
            return {"ok": False, "error": self._t("err.settings")}
        with self.lock:
            self.cfg = new
            save_config(self.folder, new)
            self._apply_cfg()
        return {"ok": True, "settings": self.settings(), "state": self.state()}

    # ---- calendar / bilanț ----
    def month(self, year: int, month: int) -> dict:
        with self.lock:
            now = self.clock()
            r = month_report(self.store, year, month, now, self._start(now), self._carry_in())
            prior_diff = r.prior.diff if r.prior else timedelta()
            days, running = [], r.carried + prior_diff
            hol = ro_holiday_names(year, self.lang)
            srv_reset = set(self.cfg.get("server_reset_days") or [])
            for c in r.cells:
                s = c.summary
                if c.counted and c.closed:
                    running += c.diff
                segs = [{"s": _midnight_secs(x.start), "e": _midnight_secs(x.start) + _secs(x.end - x.start),
                         "k": x.kind, "over": x.over}
                        for x in day_segments(self.store, c.day, now, self.break_td)]
                days.append({
                    "iso": c.day.isoformat(), "d": c.day.day, "wd": c.day.weekday(),
                    "kind": c.kind, "future": c.future, "counted": c.counted,
                    "missing": c.missing, "today": c.day == now.date(),
                    "has": s.arrival is not None, "note": self.store.notes.get(c.day, ""),
                    "holiday_name": hol.get(c.day, ""), "server_reset": c.day.isoformat() in srv_reset,
                    "worked": fmt_hm(s.worked) if s.arrival else "",
                    "diff": fmt_hm(c.diff, True) if (c.counted and (s.arrival or s.target)) else "",
                    "neg": c.diff < timedelta(), "zero": c.diff == timedelta(),
                    "arrival": f"{s.arrival:%H:%M}" if s.arrival else "",
                    "departure": f"{s.departure:%H:%M}" if s.departure else "",
                    "rested": fmt_hm(s.rested) if s.arrival else "",
                    # pentru grafice
                    "segments": segs, "rested_s": _secs(s.rested), "worked_s": _secs(s.worked),
                    "target_s": _secs(s.target),
                    "diff_s": _secs(c.diff) if c.counted else None,
                    "cum_s": _secs(running) if c.counted else None,
                })
            return {
                "year": year, "month": month, "days": days,
                "break_s": _secs(self.break_td), "carried_s": _secs(r.carried + prior_diff),
                "prior": self._prior_json(r.prior, r.year, r.month) if r.prior else None,
                "carried_min": _mins(r.carried), "diff_min": _mins(r.diff), "final_min": _mins(r.final),
                "worked": fmt_hm(r.worked), "target": fmt_hm(r.target),
                "worked_s": _secs(r.worked), "target_s": _secs(r.target), "diff_s": _secs(r.diff), "final_s": _secs(r.final),
                "diff": fmt_hm(r.diff, True), "diff_neg": r.diff < timedelta(),
                "concediu": r.concediu, "liber": r.liber, "holidays": r.holidays,
                "missing": r.missing,
                "carried": fmt_hm(r.carried, True), "carried_neg": r.carried < timedelta(),
                "final": fmt_hm(r.final, True), "final_neg": r.final < timedelta(),
                "locked": self._locked(date(year, month, 1)),
            }

    # ---- ore dinainte de aplicație ----
    @staticmethod
    def _prior_json(p, year: int, month: int) -> dict:
        return {"month": f"{year:04d}-{month:02d}", "until": p.until.isoformat(),
                "until_label": f"{p.until.day:02d}.{p.until.month:02d}",
                "worked": fmt_hm(p.worked), "target": fmt_hm(p.target), "diff": fmt_hm(p.diff, True),
                "worked_min": _mins(p.worked), "target_min": _mins(p.target), "diff_min": _mins(p.diff),
                "worked_s": _secs(p.worked), "target_s": _secs(p.target), "diff_s": _secs(p.diff)}

    def prior_list(self) -> dict:
        with self.lock:
            return {"items": [self._prior_json(p, int(m[:4]), int(m[5:7]))
                              for m, p in sorted(self.store.prior.items())]}

    def prior_suggest(self, month: str, until_iso: str = "") -> dict:
        """Ținta din calendar pentru zilele 1..until ale lunii (ca la „la zi")."""
        try:
            y, m = int(month[:4]), int(month[5:7])
            first = date(y, m, 1)
            nxt = date(y + (m == 12), m % 12 + 1, 1)
            until = date.fromisoformat(until_iso) if until_iso else nxt - timedelta(days=1)
            t = self.store.workday_target(first, until)
        except (ValueError, IndexError):
            return {"ok": False, "error": self._t("err.prior_month")}
        return {"ok": True, "until": until.isoformat(), "target_min": _mins(t)}

    def set_prior(self, month: str, until_iso: str, worked_min, target_min=None) -> dict:
        """Salvează orele lucrate înainte de aplicație pentru o lună (până la `until`).
        target_min gol = ținta calculată din calendar."""
        try:
            until = date.fromisoformat(until_iso)
            if f"{until.year:04d}-{until.month:02d}" != month:
                return {"ok": False, "error": self._t("err.prior_day")}
            worked = timedelta(seconds=round(float(worked_min) * 60))       # minute, cu zecimale permise
            if target_min in (None, ""):
                target = self.store.workday_target(date(until.year, until.month, 1), until)
            else:
                target = timedelta(seconds=round(float(target_min) * 60))
            if not (timedelta() <= worked <= timedelta(hours=1000)) or not (timedelta() <= target <= timedelta(hours=1000)):
                return {"ok": False, "error": self._t("err.prior_hours")}
            with self.lock:
                if self._locked(until):
                    return self._lock_error(until)
                self.store.set_prior(month, until, worked, target)
        except (ValueError, TypeError):
            return {"ok": False, "error": self._t("err.prior_bad")}
        return {"ok": True, **self.prior_list()}

    def delete_prior(self, month: str) -> dict:
        with self.lock:
            self.store.delete_prior(month)
        return {"ok": True, **self.prior_list()}

    def fill_prior_even(self, year: int, last_month: int) -> dict:
        """Lunile 1..last_month din `year` ca „la zi" (ore lucrate = țintă din calendar)."""
        with self.lock:
            for m in range(1, int(last_month) + 1):
                first = date(year, m, 1)
                last = date(year + (m == 12), m % 12 + 1, 1) - timedelta(days=1)
                t = self.store.workday_target(first, last)
                self.store.prior[f"{year:04d}-{m:02d}"] = Prior(last, t, t)
            self.store.save()
        return {"ok": True, **self.prior_list()}

    def day(self, iso: str) -> dict:
        with self.lock:
            now, d = self.clock(), date.fromisoformat(iso)
            s = summarize_day(self.store, d, now)
            m = self.month(d.year, d.month)
            cell = next(x for x in m["days"] if x["iso"] == iso)
            events = [{"t": t.isoformat(timespec="seconds"), "time": f"{t:%H:%M:%S}", "kind": k}
                      for t, k in self.store.events if t.date() == d]
            return {"iso": iso, "cell": cell, "events": events,
                    "off": self.store.days_off.get(d, ""), "note": self.store.notes.get(d, ""),
                    "worked": fmt_hm(s.worked), "target": fmt_hm(s.target),
                    "rested": fmt_hm(s.rested)}

    # ---- corecții ----
    def add_event(self, iso_dt: str, kind: str) -> dict:
        try:
            t = datetime.fromisoformat(iso_dt)
            with self.lock:
                if self._locked(t.date()):
                    return self._lock_error(t.date())
                self.store.add_event(t.replace(microsecond=0), kind)
        except ValueError:
            return {"ok": False, "error": self._t("err.datetime")}
        return {"ok": True}

    def delete_event(self, iso_dt: str) -> dict:
        try:
            t = datetime.fromisoformat(iso_dt)
        except ValueError:
            return {"ok": False, "error": self._t("err.datetime")}
        with self.lock:
            if self._locked(t.date()):
                return self._lock_error(t.date())
            self.store.delete_event(t)
        return {"ok": True}

    def set_day_off(self, iso: str, kind: str | None) -> dict:
        try:
            if kind not in (None, *DAY_OFF_KINDS):
                raise ValueError(kind)
            with self.lock:
                d = date.fromisoformat(iso)
                if self._locked(d):
                    return self._lock_error(d)
                self.store.set_day_off(d, kind)
        except ValueError:
            return {"ok": False, "error": self._t("err.day_type")}
        return {"ok": True}

    def set_note(self, iso: str, text: str) -> dict:
        try:
            d = date.fromisoformat(iso)
        except ValueError:
            return {"ok": False, "error": self._t("err.day")}
        with self.lock:
            if self._locked(d):
                return self._lock_error(d)
            self.store.set_note(d, text)
        return {"ok": True}

    def mark_idle_as_rest(self, from_dt: datetime, to_dt: datetime) -> dict:
        """Corecție locală: REST la începutul inactivității, WORK la revenire. Serverul nu e atins."""
        from_dt, to_dt = from_dt.replace(microsecond=0), to_dt.replace(microsecond=0)
        if to_dt <= from_dt:
            return {"ok": False, "error": self._t("err.interval")}
        with self.lock:
            for d in {from_dt.date(), to_dt.date()}:
                if self._locked(d):
                    return self._lock_error(d)
            self.store.add_event(from_dt, REST)
            self.store.add_event(to_dt, WORK)
        return {"ok": True, "note": self._t("note.idle_fixed")}

    # ---- mementouri ----
    def due_reminders(self, now: datetime) -> list[str]:
        out: list[str] = []
        c, t = self.cfg, (now.hour, now.minute)
        with self.lock:
            if (c.get("remind_start_on") and self.store.is_workday(now.date())
                    and not any(e[0].date() == now.date() for e in self.store.events)
                    and t >= _hhmm(c["remind_start"])):
                out.append("start")
            if (c.get("remind_end_on") and self.store.current_status(now) == WORK
                    and t >= _hhmm(c["remind_end"])):
                out.append("end")
            if self.store.is_workday(now.date()):
                arr = next((e[0] for e in self.store.events if e[0].date() == now.date()), None)
                if self._late_min(now, arr) > int(c.get("late_limit_min", 60)):
                    out.append("late")
            if (c.get("remind_break_on") and self.store.current_status(now) == WORK
                    and self.store.is_workday(now.date()) and t >= _hhmm(c["remind_break"])
                    and summarize_day(self.store, now.date(), now).rested < self.break_td):
                out.append("break")
        return out

    # ---- tablou de bord / an / raport ----
    def _vacation(self, year: int, today: date) -> dict:
        before = int(self.cfg.get("vacation_used_before", 0)) \
            if int(self.cfg.get("vacation_used_before_year", 0)) == year else 0
        v = vacation_summary(self.store, year, today, int(self.cfg["vacation_days_per_year"]),
                             int(self.cfg["vacation_carryover_days"]), before)
        # acumulare lunară: azi ai doar partea din drept corespunzătoare zilelor trecute (reportatele sunt întregi)
        v["accrued"] = round(vacation_accrued(v["entitled"], year, today) + v["carried"], 1)
        v["available_now"] = round(v["accrued"] - v["used"], 1)       # cât poți lua azi
        v["year_end"] = v["remaining"]                                # cât vei avea la 31.12 (minus planificate)
        return v

    def dashboard(self) -> dict:
        with self.lock:
            now = self.clock()
            today, start, carry_in = now.date(), self._start(now), self._carry_in()
            monday = today - timedelta(days=today.weekday())
            week, w_worked, w_target, w_diff = [], timedelta(), timedelta(), timedelta()
            w_full, w_all = timedelta(), timedelta()       # w_all = lucrat inclusiv ziua în curs (pentru „mai ai”)
            for i in range(7):
                c = day_cell(self.store, monday + timedelta(days=i), now, start)
                s = c.summary
                if self.store.is_workday(c.day):
                    w_full += self.store.target_for(c.day)
                shown = c.counted and bool(s.arrival or s.target)
                if c.counted:
                    w_all += s.worked
                if c.counted and c.closed:      # diferența săptămânii: doar zile încheiate (ziua în curs nu se scade cât nu e gata)
                    w_worked += s.worked
                    w_target += s.target
                    w_diff += c.diff
                week.append({
                    "iso": c.day.isoformat(), "d": c.day.day, "wd": c.day.weekday(), "kind": c.kind,
                    "worked": fmt_hm(s.worked) if s.arrival else "", "worked_s": _secs(s.worked),
                    "target_s": _secs(s.target),
                    "diff": fmt_hm(c.diff, True) if shown else "",
                    "diff_s": _secs(c.diff) if c.counted else None,
                    "today": c.day == today, "future": c.future})
            st = self.state()
            return {
                "week": week, "week_worked": fmt_hm(w_worked), "week_target": fmt_hm(w_target),
                "week_diff": fmt_hm(w_diff, True), "week_diff_neg": w_diff < timedelta(),
                "week_full": fmt_hm(w_full), "week_left": fmt_hm(max(timedelta(), w_full - w_all)),
                "week_done": w_all >= w_full > timedelta(),
                "week_worked_s": _secs(w_worked), "week_target_s": _secs(w_target), "week_diff_s": _secs(w_diff),
                "week_left_s": _secs(max(timedelta(), w_full - w_all)),
                "month_diff": st["month"], "month_diff_neg": st["month_neg"],
                "total": st["total"], "total_neg": st["total_neg"],
                "vacation": self._vacation(today.year, today),
                "events_today": [{"time": f"{t:%H:%M:%S}", "kind": k}
                                 for t, k in self.store.events if t.date() == today],
            }

    def year(self, year: int) -> dict:
        with self.lock:
            now, start = self.clock(), self._start(self.clock())
            days, worked, target, diff = [], timedelta(), timedelta(), timedelta()
            hol = ro_holiday_names(year, self.lang)
            d = date(year, 1, 1)
            while d.year == year:
                c = day_cell(self.store, d, now, start)
                s = c.summary
                if c.counted and c.closed:
                    worked += s.worked
                    target += s.target
                    diff += c.diff
                days.append({"iso": d.isoformat(), "d": d.day, "m": d.month, "wd": d.weekday(),
                             "kind": c.kind, "has": s.arrival is not None, "missing": c.missing,
                             "future": c.future, "worked_s": _secs(s.worked),
                             "target_s": _secs(s.target),
                             "closed": bool(c.closed), "today": d == now.date(), "holiday_name": hol.get(d, ""),
                             "diff_s": _secs(c.diff) if c.counted else None})
                d += timedelta(days=1)
            prior = {}
            for mk, p in self.store.prior.items():
                if mk.startswith(f"{year:04d}-") and p.until >= start:
                    worked, target, diff = worked + p.worked, target + p.target, diff + p.diff
                    prior[int(mk[5:7])] = self._prior_json(p, year, int(mk[5:7]))
            return {"year": year, "days": days, "worked": fmt_hm(worked), "target": fmt_hm(target),
                    "worked_s": _secs(worked), "target_s": _secs(target), "diff_s": _secs(diff),
                    "diff": fmt_hm(diff, True), "diff_neg": diff < timedelta(), "prior": prior,
                    "diff_min": _mins(diff)}

    def report_data(self, year: int, month: int) -> dict:
        with self.lock:
            now = self.clock()
            m = self.month(year, month)
            keys = ("iso", "d", "wd", "kind", "arrival", "departure", "worked", "rested",
                    "diff", "neg", "missing", "counted")
            out = {"year": year, "month": month,
                   "month_name_ro": f"{MONTHS_RO[month - 1]} {year}", "lang": self.lang,
                   "month_name": f"{month_name(month, self.lang)} {year}",
                   "generated": f"{now:%d.%m.%Y %H:%M}", "employee": self.cfg.get("employee_name", ""),
                   "days": [{k: x[k] for k in keys} for x in m["days"]]}
            for k in ("worked", "target", "diff", "diff_neg", "carried", "final", "final_neg",
                      "concediu", "liber", "holidays", "missing", "locked",
                      "carried_min", "diff_min", "final_min", "prior"):
                out[k] = m[k]
            out["vacation"] = self._vacation(year, now.date())
            return out

    # ---- export ----
    def export_csv(self, year: int, month: int, path: str) -> dict:
        with self.lock:
            now = self.clock()
            r = month_report(self.store, year, month, now, self._start(now), self._carry_in())
        try:
            Path(path).write_text(report_csv(r, self.cfg.get("employee_name", ""), self.lang),
                                  encoding="utf-8-sig", newline="")
        except OSError as e:
            return {"ok": False, "error": self._t("err.write", t=type(e).__name__)}
        return {"ok": True, "path": path}
