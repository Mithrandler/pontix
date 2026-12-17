"""Texte în română și engleză pentru partea Python (controller, tray, notificări, raport, CSV).
tr(key, lang, **vars): {nume} se înlocuiește cu vars; limbă necunoscută = română; cheie lipsă = cheia însăși.
Interfața web are propriul dicționar în web/js/i18n.js (cu aceleași reguli)."""
from __future__ import annotations

LANGS = ("ro", "en")
DEFAULT_LANG = "ro"


def norm_lang(code) -> str:
    return code if code in LANGS else DEFAULT_LANG


RO = {
    # --- stare / ecran Azi ---
    "label.none": "În afara programului",
    "label.working": "LUCREZI",
    "label.resting": "PAUZĂ",
    "next.pause": "Mergi în pauză",
    "next.start": "Începe lucrul",
    "sched.detail": "{work} lucru + {brk} min pauză",
    "sched.late": " · întârziere {n} min",
    "sched.late_warn": " — anunță!",
    "dayoff.holiday": "Sărbătoare legală · {name}",
    "dayoff.concediu": "Concediu",
    "dayoff.liber": "Zi liberă",
    "dayoff.legal": "Eveniment familial",
    "dayoff.weekend": "Weekend",
    "dayoff.none": "Zi fără program",
    # --- unități și date ---
    "u.hour1": "oră", "u.hourN": "ore", "u.min1": "minut", "u.minN": "minute", "u.and": "și", "u.of": "de",
    "wd.long": "luni|marți|miercuri|joi|vineri|sâmbătă|duminică",
    "mon.long": "ianuarie|februarie|martie|aprilie|mai|iunie|iulie|august|septembrie|octombrie|noiembrie|decembrie",
    # --- erori / mesaje către UI ---
    "err.locked": "Luna {m}.{y} e închisă. Redeschide-o din Bilanț.",
    "err.need_setup": "Lipește comanda curl în Setări înainte de prima pontare.",
    "err.cooldown": "Poți comuta din nou peste {t} (minim 2 minute între comutări).",
    "err.post": "Serverul nu a răspuns ({detail}): verifică internetul. Nimic salvat; poți încerca din nou peste 2 minute.",
    "err.seen": " (răspuns: {x})",
    "err.refused": "Serverul nu a trimis starea{seen}: ori au trecut sub 2 minute de la ultima comutare, "
                   "ori nu e internet. Nimic salvat; poți încerca din nou peste 2 minute.",
    "ntf.server_reset": "Serverul de pontaj s-a resetat azi (arată 0:00 lucrat). Orele tale sunt păstrate în Pontix.",
    "note.server_state": "Serverul e pe {state}; am înregistrat starea serverului.",
    "note.server_synced": "Am găsit o pontare făcută din afara aplicației ({what} la {t}) și am adăugat-o.",
    "note.kind_rest": "pauză", "note.kind_work": "lucru",
    "note.server_times": "Server: lucrat {w}, pauză {r}.",
    "err.vac_year": "Zilele de concediu: între 0 și 60 pe an.",
    "err.vac_left": "Zilele rămase sunt prea multe față de totalul pe an.",
    "err.need_curl": "Lipește comanda curl a firmei sau alege modul test.",
    "err.carry_num": "Orele de la început trebuie să fie un număr.",
    "err.week_day": "Fiecare zi: între 0 și 24 de ore.",
    "err.target": "Ținta trebuie să fie între 1 și 24 de ore.",
    "err.vac60": "Zilele de concediu: între 0 și 60.",
    "err.idle": "Inactivitate: între 1 și 240 de minute.",
    "err.break": "Pauza trebuie să fie între 0 și 240 de minute.",
    "err.repeat": "Repetarea popup-ului: între 1 și 120 de minute.",
    "err.settings": "Valori invalide în setări (verifică numerele și data AAAA-LL-ZZ).",
    "err.lang": "Limbă necunoscută.",
    "err.prior_month": "Luna trebuie să fie AAAA-LL, iar ziua în aceeași lună.",
    "err.prior_day": "Ziua trebuie să fie în luna aleasă.",
    "err.prior_hours": "Orele trebuie să fie între 0 și 1000.",
    "err.prior_bad": "Lună, zi sau ore invalide.",
    "err.datetime": "Dată/oră invalidă.",
    "err.day_type": "Zi sau tip invalid.",
    "err.day": "Zi invalidă.",
    "err.interval": "Interval invalid.",
    "note.idle_fixed": "Corectat local. Serverul nu a fost modificat.",
    "err.write": "Nu am putut scrie fișierul ({t}).",
    "curl.empty": "Comanda curl e goală.",
    "curl.quotes": "Ghilimele neînchise în comanda curl.",
    "curl.nourl": "Nu am găsit un URL http(s) în comanda curl.",
    # --- notificări / mesaje de zi ---
    "notif.hour_more": "Ai mai recuperat o oră. Mai ai de recuperat {d}.",
    "notif.extra": "Ai {d} în plus în total. Ce lucrezi acum e în plus.",
    "notif.zero": "Ești la zi! Ai recuperat toate orele. De acum, ce lucrezi e în plus.",
    "notif.break_warn": "Mai ai {d} de pauză pe care nu ți-ai luat.",
    "notif.break_left": "Mai ai {d} de pauză pe care nu ți-ai luat. E obligatorie, intră în program.",
    "bal.neg": "Ai de recuperat {d}.",
    "bal.pos": "Ai în plus {d}.",
    "bal.zero": "Ești la zi.",
    "fw.evening": "Seară bună!",
    "fw.back": "Ne vedem {wd}, {d} {mon}.",
    "fw.vacation": "Concediu plăcut! {back}",
    "fw.holidays": "Zile libere plăcute ({hol})! {back}",
    "fw.dayoff": "Zi liberă plăcută! {back}",
    "fw.weekend": "Weekend plăcut!",
    "fw.days": "Zile libere plăcute! {back}",
    "eod.exact": "exact",
    "eod.msg": "{fw} Azi: {w} lucrat ({d}). {bal}",
    "done.break_ok": "Pauză {t}.",
    "done.break_short": "Pauză doar {t} din {b} (obligatorie, intră în program).",
    "done.rest": " Dacă mai rămâi, recuperezi din cele {d}.",
    "done.hours": "{n} ore",
    "done.msg": "Ai făcut cele {ore} de azi ✓ {brk}{rest}",
    # --- tray / ferestre / notificări aplicație ---
    "tray.show": "Arată fereastra",
    "tray.toggle": "Comută",
    "tray.quit": "Ieșire",
    "tray.title": "{label} · lucrat {w}",
    "win.popup": "Pontix · pauză",
    "win.test": " [test]",
    "ntf.pause_over": "Pauza a depășit limita.",
    "ntf.late": "Ai întârziat mai mult de o oră față de program. Trebuie să anunți.",
    "ntf.start": "Nu ai pontat azi. Pornește lucrul din Pontix.",
    "ntf.end": "E trecut de ora de plecare și ești încă în starea LUCREZI.",
    "ntf.hotkey": "Scurtătura {k} e folosită de alt program și nu a putut fi activată.",
    "ntf.error": "Eroare",
    "err.report_tpl": "Lipsește șablonul raportului (report.html).",
    "err.report_open": "Nu am putut deschide raportul ({t}).",
    "warn.autostart_setup": "Nu am putut seta pornirea cu Windows; o poți bifa din Setări › Aplicație.",
    "warn.autostart": "Nu am putut modifica pornirea cu Windows.",
    "err.confirm_expired": "Confirmarea a expirat.",
    "err.only_installed": "Disponibil doar în aplicația instalată.",
    "err.no_staged": "Nu există o actualizare pregătită.",
    "box.running": "Pontix rulează deja sau încă pornește (la prima rulare antivirusul poate scana "
                   "fișierele câteva secunde). Caută iconul din zona de notificări (tray).",
    "box.crash_title": "Pontix a crăpat",
    "box.crash_saved": "Salvat și în {path}",
    # --- actualizări ---
    "upd.check_failed": "Nu am putut verifica actualizările.",
    "upd.latest": "Ai ultima versiune.",
    "upd.only_installed": "Versiunea {v} e disponibilă, dar actualizarea merge doar în aplicația instalată.",
    "upd.ready": "Versiunea {v} e gata.",
    "upd.failed": "Actualizarea a eșuat.",
    "upd.failed_detail": "Actualizarea a eșuat: {e}",
    "upd.notice": "Versiunea {v} e gata. Se instalează singură când nu folosești Pontix (sau Setări › Actualizează acum).",
    "ntf.updated": "Pontix s-a actualizat la versiunea {v}.",
    "ntf.doneRest": "Pauză începută la {t}",
    "ntf.doneWork": "Lucrezi din {t}",
    "ntf.leftRest": "Ai {l} de pauză rămasă.",
    "ntf.restNone": "Pauza de azi e consumată.",
    "ntf.leftWork": "Mai ai {l} · pleci la {e}.",
    "ntf.workDone": "Ai făcut orele de azi.",
    # etichetele cardului de notificare Pontix (toast.html)
    "ntf.lbl_restStart": "Pauză începută", "ntf.lbl_workStart": "Înapoi la lucru", "ntf.lbl_over": "Pauză depășită",
    "ntf.over_sub": "În pauză {r} din {b} permise.", "ntf.lbl_done": "Ziua e completă", "ntf.lbl_break": "Pauza obligatorie",
    "ntf.lbl_overtime": "Recuperare", "ntf.lbl_remind": "Memento", "ntf.lbl_day": "Final de zi", "ntf.lbl_server": "Server",
    "ntf.lbl_update": "Actualizare", "ntf.lbl_hotkey": "Scurtătură",
    # --- raport CSV ---
    "csv.employee": "Angajat",
    "csv.head": "Data;Tip;Sosire;Plecare;Lucrat;Pauză;Țintă;Diferență",
    "csv.prior": "Înainte de aplicație (până la {d})",
    "csv.worked": "Ore lucrate", "csv.target": "Ore țintă", "csv.diff": "Plus/minus",
    "csv.vac": "Zile concediu", "csv.off": "Zile liber", "csv.hol": "Sărbători legale (zile lucrătoare)",
    "csv.missing": "Zile fără pontaj", "csv.carried": "Ore +/− din luna trecută", "csv.total": "Total ore +/−",
}

EN = {
    "label.none": "Outside working hours",
    "label.working": "WORKING",
    "label.resting": "ON BREAK",
    "next.pause": "Go on break",
    "next.start": "Start work",
    "sched.detail": "{work} work + {brk} min break",
    "sched.late": " · {n} min late",
    "sched.late_warn": " — let them know!",
    "dayoff.holiday": "Public holiday · {name}",
    "dayoff.concediu": "Vacation",
    "dayoff.liber": "Day off",
    "dayoff.legal": "Family event",
    "dayoff.weekend": "Weekend",
    "dayoff.none": "No scheduled work",
    "u.hour1": "hour", "u.hourN": "hours", "u.min1": "minute", "u.minN": "minutes", "u.and": "and", "u.of": "",
    "wd.long": "Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday",
    "mon.long": "January|February|March|April|May|June|July|August|September|October|November|December",
    "err.locked": "Month {m}.{y} is closed. Reopen it from Statistics.",
    "err.need_setup": "Paste the curl command in Settings before the first punch.",
    "err.cooldown": "You can switch again in {t} (at least 2 minutes between switches).",
    "err.post": "The server did not respond ({detail}): check the internet. Nothing saved; you can try again in 2 minutes.",
    "err.seen": " (response: {x})",
    "err.refused": "The server did not send the state{seen}: either less than 2 minutes have passed since the last switch, "
                   "or there is no internet. Nothing saved; you can try again in 2 minutes.",
    "ntf.server_reset": "The time-tracking server reset today (it shows 0:00 worked). Your hours are kept in Pontix.",
    "note.server_state": "The server is on {state}; I recorded the server's state.",
    "note.server_synced": "Found a clock-in made outside the app ({what} at {t}) and added it.",
    "note.kind_rest": "break", "note.kind_work": "work",
    "note.server_times": "Server: worked {w}, break {r}.",
    "err.vac_year": "Vacation days: between 0 and 60 per year.",
    "err.vac_left": "The remaining days are too many compared to the yearly total.",
    "err.need_curl": "Paste the company's curl command or choose test mode.",
    "err.carry_num": "The starting hours must be a number.",
    "err.week_day": "Each day: between 0 and 24 hours.",
    "err.target": "The target must be between 1 and 24 hours.",
    "err.vac60": "Vacation days: between 0 and 60.",
    "err.idle": "Inactivity: between 1 and 240 minutes.",
    "err.break": "The break must be between 0 and 240 minutes.",
    "err.repeat": "Popup repeat: between 1 and 120 minutes.",
    "err.settings": "Invalid values in settings (check the numbers and the YYYY-MM-DD date).",
    "err.lang": "Unknown language.",
    "err.prior_month": "The month must be YYYY-MM and the day in the same month.",
    "err.prior_day": "The day must be in the chosen month.",
    "err.prior_hours": "Hours must be between 0 and 1000.",
    "err.prior_bad": "Invalid month, day or hours.",
    "err.datetime": "Invalid date/time.",
    "err.day_type": "Invalid day or type.",
    "err.day": "Invalid day.",
    "err.interval": "Invalid interval.",
    "note.idle_fixed": "Corrected locally. The server was not changed.",
    "err.write": "Could not write the file ({t}).",
    "curl.empty": "The curl command is empty.",
    "curl.quotes": "Unclosed quotes in the curl command.",
    "curl.nourl": "No http(s) URL found in the curl command.",
    "notif.hour_more": "You made up another hour. You still need to make up {d}.",
    "notif.extra": "You have {d} extra in total. Whatever you work now is extra.",
    "notif.zero": "You're up to date! You made up all the hours. From now on, what you work is extra.",
    "notif.break_warn": "You still have {d} of break you haven't taken.",
    "notif.break_left": "You still have {d} of break you haven't taken. It is mandatory and counts as part of your schedule.",
    "bal.neg": "You need to make up {d}.",
    "bal.pos": "You have {d} extra.",
    "bal.zero": "You're up to date.",
    "fw.evening": "Have a good evening!",
    "fw.back": "See you on {wd}, {d} {mon}.",
    "fw.vacation": "Enjoy your vacation! {back}",
    "fw.holidays": "Enjoy the days off ({hol})! {back}",
    "fw.dayoff": "Enjoy your day off! {back}",
    "fw.weekend": "Have a nice weekend!",
    "fw.days": "Enjoy the days off! {back}",
    "eod.exact": "exactly",
    "eod.msg": "{fw} Today: {w} worked ({d}). {bal}",
    "done.break_ok": "Break {t}.",
    "done.break_short": "Break only {t} of {b} (mandatory, counts as part of your schedule).",
    "done.rest": " If you stay longer, you make up from the {d}.",
    "done.hours": "{n} hours",
    "done.msg": "You've done your {ore} today ✓ {brk}{rest}",
    "tray.show": "Show window",
    "tray.toggle": "Toggle",
    "tray.quit": "Quit",
    "tray.title": "{label} · worked {w}",
    "win.popup": "Pontix · break",
    "win.test": " [test]",
    "ntf.pause_over": "The break went over the limit.",
    "ntf.late": "You are more than an hour late for your schedule. You need to report it.",
    "ntf.start": "You haven't punched in today. Start work from Pontix.",
    "ntf.end": "It's past your leaving time and you are still on WORKING.",
    "ntf.hotkey": "The shortcut {k} is used by another program and could not be enabled.",
    "ntf.error": "Error",
    "err.report_tpl": "The report template (report.html) is missing.",
    "err.report_open": "Could not open the report ({t}).",
    "warn.autostart_setup": "Could not set start with Windows; you can tick it in Settings › App.",
    "warn.autostart": "Could not change start with Windows.",
    "err.confirm_expired": "The confirmation has expired.",
    "err.only_installed": "Available only in the installed app.",
    "err.no_staged": "There is no update ready.",
    "box.running": "Pontix is already running or still starting (on the first run the antivirus may scan "
                   "the files for a few seconds). Look for the icon in the notification area (tray).",
    "box.crash_title": "Pontix crashed",
    "box.crash_saved": "Also saved in {path}",
    "upd.check_failed": "Could not check for updates.",
    "upd.latest": "You have the latest version.",
    "upd.only_installed": "Version {v} is available, but updating works only in the installed app.",
    "upd.ready": "Version {v} is ready.",
    "upd.failed": "The update failed.",
    "upd.failed_detail": "The update failed: {e}",
    "upd.notice": "Version {v} is ready. It installs by itself when you're not using Pontix (or Settings › Update now).",
    "ntf.updated": "Pontix was updated to version {v}.",
    "ntf.doneRest": "Break started at {t}",
    "ntf.doneWork": "Working since {t}",
    "ntf.leftRest": "You have {l} of break left.",
    "ntf.restNone": "Today's break is used up.",
    "ntf.leftWork": "{l} to go · you can leave at {e}.",
    "ntf.workDone": "You've done today's hours.",
    "ntf.lbl_restStart": "Break started", "ntf.lbl_workStart": "Back to work", "ntf.lbl_over": "Break over the limit",
    "ntf.over_sub": "On break {r} of the {b} allowed.", "ntf.lbl_done": "Day complete", "ntf.lbl_break": "Mandatory break",
    "ntf.lbl_overtime": "Make-up hours", "ntf.lbl_remind": "Reminder", "ntf.lbl_day": "End of day", "ntf.lbl_server": "Server",
    "ntf.lbl_update": "Update", "ntf.lbl_hotkey": "Shortcut",
    "csv.employee": "Employee",
    "csv.head": "Date;Type;Arrival;Departure;Worked;Break;Target;Difference",
    "csv.prior": "Before the app (until {d})",
    "csv.worked": "Hours worked", "csv.target": "Target hours", "csv.diff": "Plus/minus",
    "csv.vac": "Vacation days", "csv.off": "Days off", "csv.hol": "Public holidays (working days)",
    "csv.missing": "Days without punches", "csv.carried": "Hours +/− from last month", "csv.total": "Total hours +/−",
}

DICT = {"ro": RO, "en": EN}


def tr(key: str, lang: str = DEFAULT_LANG, **kw) -> str:
    s = DICT.get(lang, RO).get(key)
    if s is None:
        s = RO.get(key, key)
    if kw:
        try:
            return s.format(**kw)
        except (KeyError, IndexError, ValueError):
            return s
    return s


def weekday(i: int, lang: str = DEFAULT_LANG) -> str:
    """Numele lung al zilei (0 = luni)."""
    return tr("wd.long", lang).split("|")[i]


def month_name(m: int, lang: str = DEFAULT_LANG) -> str:
    """Numele lunii (1 = ianuarie)."""
    return tr("mon.long", lang).split("|")[m - 1]


def dur(minutes: int, lang: str = DEFAULT_LANG) -> str:
    """Ca P.roDur din JS: RO „5 ore și 38 de minute”, „1 oră”, „20 de minute”; EN „5 hours and 38 minutes”."""
    def unit(n: int, one: str, many: str) -> str:
        if lang == "en":
            return f"{n} {one if n == 1 else many}"
        return f"1 {one}" if n == 1 else (f"{n} {many}" if n == 0 or 1 <= n % 100 <= 19 else f"{n} de {many}")
    a = abs(int(round(minutes)))
    h, m = divmod(a, 60)
    H, M = unit(h, tr("u.hour1", lang), tr("u.hourN", lang)), unit(m, tr("u.min1", lang), tr("u.minN", lang))
    and_ = tr("u.and", lang)
    return f"{H} {and_} {M}" if h and m else H if h else M if m else f"0 {tr('u.minN', lang)}"


def holiday_name(ro_name: str, lang: str = DEFAULT_LANG) -> str:
    """Numele sărbătorii în limba cerută; accepte și nume compuse „Ziua Copilului · Rusaliile”."""
    if lang != "en":
        return ro_name
    return " · ".join(HOLIDAYS_EN.get(p, p) for p in ro_name.split(" · "))


HOLIDAYS_EN = {
    "Anul Nou": "New Year", "Boboteaza": "Epiphany", "Sf. Ioan": "St. John's Day",
    "Unirea Principatelor": "Union of the Principalities", "Ziua Muncii": "Labour Day",
    "Ziua Copilului": "Children's Day", "Sf. Maria": "Assumption of Mary", "Sf. Andrei": "St. Andrew's Day",
    "Ziua Națională": "National Day", "Crăciunul": "Christmas", "Vinerea Mare": "Good Friday",
    "Paștele": "Orthodox Easter", "Rusaliile": "Pentecost",
}
