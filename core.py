"""Logica pură a pontajului: fără UI, fără rețea."""
from __future__ import annotations

import csv
import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

from i18n import tr, holiday_name

WORK, REST = "WORK", "REST"
TARGET = timedelta(hours=8)
BREAK = timedelta(minutes=30)
DAY_OFF_KINDS = ("CONCEDIU", "LIBER", "LEGAL")   # LEGAL = zi liberă dată de stat (deces, căsătorie…): nu scade din cele 21 de zile


# ---------- zile libere ----------

def orthodox_easter(year: int) -> date:
    """Paștele ortodox (Meeus, calendar iulian + 13 zile)."""
    a, b, c = year % 4, year % 7, year % 19
    d = (19 * c + 15) % 30
    e = (2 * a + 4 * b - d + 34) % 7
    month = (d + e + 114) // 31
    day = (d + e + 114) % 31 + 1
    return date(year, month, day) + timedelta(days=13)


def ro_holidays(year: int) -> set[date]:
    e = orthodox_easter(year)
    fixed = [(1, 1), (1, 2), (1, 6), (1, 7), (1, 24), (5, 1), (6, 1),
             (8, 15), (11, 30), (12, 1), (12, 25), (12, 26)]
    days = {date(year, m, d) for m, d in fixed}
    days |= {e - timedelta(days=2), e, e + timedelta(days=1),
             e + timedelta(days=49), e + timedelta(days=50)}
    return days


def ro_holiday_names(year: int, lang: str = "ro") -> dict[date, str]:
    """Numele sărbătorilor legale cu zi liberă (Codul muncii, art. 139); aceleași zile ca ro_holidays().
    lang="en": numele în engleză (ex. „Good Friday”, „Orthodox Easter”)."""
    if lang != "ro":
        return {d: holiday_name(n, lang) for d, n in ro_holiday_names(year).items()}
    e = orthodox_easter(year)
    named = [((1, 1), "Anul Nou"), ((1, 2), "Anul Nou"), ((1, 6), "Boboteaza"), ((1, 7), "Sf. Ioan"),
             ((1, 24), "Unirea Principatelor"), ((5, 1), "Ziua Muncii"), ((6, 1), "Ziua Copilului"),
             ((8, 15), "Sf. Maria"), ((11, 30), "Sf. Andrei"), ((12, 1), "Ziua Națională"),
             ((12, 25), "Crăciunul"), ((12, 26), "Crăciunul")]
    names: dict[date, str] = {}
    def add(d: date, n: str) -> None:
        names[d] = f"{names[d]} · {n}" if d in names else n
    for (m, d), n in named:
        add(date(year, m, d), n)
    for off, n in [(-2, "Vinerea Mare"), (0, "Paștele"), (1, "Paștele"), (49, "Rusaliile"), (50, "Rusaliile")]:
        add(e + timedelta(days=off), n)
    return names


# ---------- stocare ----------

def default_week_targets(target: timedelta = TARGET) -> list:
    return [target] * 5 + [timedelta(), timedelta()]


@dataclass
class Prior:
    """Ore dinaintea aplicației pentru o lună: zilele până la `until` nu au pontaj în aplicație,
    ci doar totalul lucrat și ținta (ex. luna 2026-11: până pe 24, 130:33 lucrate din 136:00)."""
    until: date
    worked: timedelta
    target: timedelta

    @property
    def diff(self) -> timedelta:
        return self.worked - self.target


@dataclass
class Store:
    """Evenimente + zile libere, în fișiere CSV simple."""
    folder: Path
    events: list[tuple[datetime, str]] = field(default_factory=list)
    days_off: dict[date, str] = field(default_factory=dict)
    week_targets: list = field(default_factory=lambda: default_week_targets())  # 7 x timedelta, L..D
    notes: dict[date, str] = field(default_factory=dict)
    prior: dict[str, Prior] = field(default_factory=dict)       # „AAAA-LL" -> ore dinainte de aplicație
    break_td: timedelta = BREAK                                 # pauza fixă scăzută din prezență (setată din config)

    def is_prior(self, d: date) -> bool:
        p = self.prior.get(f"{d.year:04d}-{d.month:02d}")
        return p is not None and d <= p.until

    def set_prior(self, month: str, until: date, worked: timedelta, target: timedelta) -> None:
        if f"{until.year:04d}-{until.month:02d}" != month:
            raise ValueError("until nu e în luna indicată")
        if worked < timedelta() or target < timedelta():
            raise ValueError("ore negative")
        self.prior[month] = Prior(until, worked, target)
        self.save()

    def delete_prior(self, month: str) -> None:
        self.prior.pop(month, None)
        self.save()

    def workday_target(self, first: date, last: date) -> timedelta:
        """Ținta (din program și calendar, cu sărbători) pentru zilele din [first, last]."""
        total, d = timedelta(), first
        while d <= last:
            if self.is_workday(d):
                total += self.target_for(d)
            d += timedelta(days=1)
        return total

    @property
    def target(self) -> timedelta:
        """Compatibilitate: ținta de luni."""
        return self.week_targets[0]

    @target.setter
    def target(self, v: timedelta) -> None:
        """Compatibilitate: setează L-V (sâmbăta/duminica rămân neschimbate)."""
        for i in range(5):
            self.week_targets[i] = v

    def target_for(self, d: date) -> timedelta:
        return self.week_targets[d.weekday()]

    def is_workday(self, d: date) -> bool:
        return is_workday(d, self.days_off, self.week_targets)

    def is_workday_ignoring_off(self, d: date) -> bool:
        """Ca is_workday, dar fără a ține cont de zilele libere/concediu (pentru concediu)."""
        return is_workday(d, {}, self.week_targets)

    @property
    def _ev(self) -> Path:
        return self.folder / "events.csv"

    @property
    def _off(self) -> Path:
        return self.folder / "days_off.csv"

    @property
    def _notes(self) -> Path:
        return self.folder / "notes.csv"

    @property
    def _prior(self) -> Path:
        return self.folder / "prior.csv"

    def set_note(self, d: date, text: str) -> None:
        text = " ".join((text or "").split())[:500]
        if text:
            self.notes[d] = text
        else:
            self.notes.pop(d, None)
        self.save()

    def load(self) -> "Store":
        self.folder.mkdir(parents=True, exist_ok=True)
        self.events, self.days_off, self.notes, self.prior = [], {}, {}, {}
        if self._prior.exists():
            with self._prior.open(newline="", encoding="utf-8-sig") as f:
                for row in csv.reader(f):
                    if len(row) >= 4:
                        self.prior[row[0]] = Prior(date.fromisoformat(row[1]), timedelta(seconds=int(row[2])),
                                                   timedelta(seconds=int(row[3])))
        if self._notes.exists():
            with self._notes.open(newline="", encoding="utf-8-sig") as f:
                for row in csv.reader(f):
                    if len(row) >= 2:
                        self.notes[date.fromisoformat(row[0])] = row[1]
        if self._ev.exists():
            with self._ev.open(newline="", encoding="utf-8-sig") as f:
                for row in csv.reader(f):
                    if row:
                        self.events.append((datetime.fromisoformat(row[0]), row[1]))
        if self._off.exists():
            with self._off.open(newline="", encoding="utf-8-sig") as f:
                for row in csv.reader(f):
                    if row:
                        self.days_off[date.fromisoformat(row[0])] = row[1]
        self.events.sort()
        return self

    def save(self) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        with self._ev.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            for t, k in sorted(self.events):
                w.writerow([t.isoformat(timespec="seconds"), k])
        with self._off.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            for d, k in sorted(self.days_off.items()):
                w.writerow([d.isoformat(), k])
        with self._notes.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            for d, t in sorted(self.notes.items()):
                w.writerow([d.isoformat(), t])
        with self._prior.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            for m, p in sorted(self.prior.items()):
                w.writerow([m, p.until.isoformat(), int(p.worked.total_seconds()),
                            int(p.target.total_seconds())])      # secunde, ca totalul lunii să iasă exact

    def add_event(self, t: datetime, kind: str) -> None:
        if kind not in (WORK, REST):
            raise ValueError(kind)
        self.events.append((t, kind))
        self.events.sort()
        self.save()

    def delete_event(self, t: datetime) -> None:
        self.events = [e for e in self.events if e[0] != t]
        self.save()

    def set_day_off(self, d: date, kind: str | None) -> None:
        if kind is None:
            self.days_off.pop(d, None)
        else:
            if kind not in DAY_OFF_KINDS:
                raise ValueError(kind)
            self.days_off[d] = kind
        self.save()

    def next_kind(self, now: datetime) -> str:
        """Ce eveniment produce următoarea comutare."""
        if not self.events or self.events[-1][0].date() != now.date():
            return WORK
        return REST if self.events[-1][1] == WORK else WORK

    def current_status(self, now: datetime) -> str | None:
        """WORK / REST azi, None dacă azi nu există evenimente."""
        today = [e for e in self.events if e[0].date() == now.date()]
        return today[-1][1] if today else None


# ---------- calcul ----------

@dataclass
class DaySummary:
    day: date
    arrival: datetime | None
    departure: datetime | None  # ultimul REST fără WORK după el (sau None)
    worked: timedelta
    rested: timedelta
    target: timedelta
    work_raw: timedelta = timedelta()   # doar intervalele WORK (fără credit de pauză)
    net: timedelta = timedelta()        # „lucrat” înainte de plafonarea la 0 (folosit la estimarea plecării)

    @property
    def diff(self) -> timedelta:
        return self.worked - self.target


def is_workday(d: date, days_off: dict[date, str], targets: list | None = None) -> bool:
    """Zi lucrătoare: nu e sărbătoare, nu e zi liberă și ținta zilei din săptămână e > 0."""
    tg = targets if targets is not None else default_week_targets()
    return tg[d.weekday()] > timedelta() and d not in ro_holidays(d.year) and d not in days_off


def summarize_day(store: Store, d: date, now: datetime) -> DaySummary:
    if store.is_prior(d):       # zi dinaintea aplicației: intră doar prin totalul lunii (Prior)
        return DaySummary(d, None, None, timedelta(), timedelta(), timedelta())
    evs = [e for e in store.events if e[0].date() == d]
    work = rested = rest_between = open_rest = timedelta()
    for i, (t, k) in enumerate(evs):
        if i + 1 < len(evs):
            end = evs[i + 1][0]
        elif d == now.date():
            end = max(now, t)  # interval deschis, doar azi
        else:
            end = None  # ultimul eveniment dintr-o zi trecută = plecare
        if end is None:
            continue
        if k == WORK:
            work += end - t
        elif i + 1 < len(evs):  # REST urmat de WORK
            rested += end - t
            rest_between += end - t
        else:
            rested += end - t  # azi, pauză în curs
            open_rest = end - t
    # Ca la HR (confirmat 16.12.2026: HR 4:00 de recuperat = calculul de mai jos, la 4 min): prezența (primul → ultimul
    # eveniment) minus pauza REALĂ, dar minim pauza obligatorie. Adică: pauza sub 30 min se scade tot ca 30 min,
    # pauza peste 30 min se scade întreagă. Echivalent: timpul pe WORK − partea neluată din pauza obligatorie.
    target = store.target_for(d) if store.is_workday(d) else timedelta()
    brk = store.break_td if target > timedelta() else timedelta()      # zi fără țintă (weekend / sărbătoare / concediu): nimic nu se scade
    total_rest = rest_between + open_rest
    net = work + total_rest - max(brk, total_rest) if evs else timedelta()
    if d == now.date():
        # azi: pauza neluată încă nu se scade (ziua nu e încheiată; ar arăta cu 30 min mai puțin decât ai lucrat)
        net += max(timedelta(), brk - rested)
    arrival = evs[0][0] if evs else None
    departure = evs[-1][0] if evs and evs[-1][1] == REST and d != now.date() else None
    return DaySummary(d, arrival, departure, max(timedelta(), net), rested, target, work, net)


def reconcile_external(store: Store, now: datetime, server_kind: str,
                       times: tuple[timedelta, timedelta] | None, break_td: timedelta | None = None) -> datetime | None:
    """Ora unei comutări făcute din afara aplicației (ex. scriptul firmei), dedusă din totalurile serverului.
    Evenimentul lipsit are tipul pe care l-ar fi produs aplicația (next_kind). Se folosesc sumele BRUTE
    (work_raw / rested): serverul numără timpul pe stări, fără regula pauzei incluse din `worked`."""
    local_kind = store.next_kind(now)
    if times is None or server_kind == local_kind:
        return None
    today = [e for e in store.events if e[0].date() == now.date()]
    if not today:
        return None
    if times[0] < timedelta(minutes=1):     # server resetat: nu avem pe ce ne baza
        return None
    s = summarize_day(store, now.date(), now)
    delta = (times[1] - s.rested) if local_kind == REST else (times[0] - s.work_raw)
    if delta <= timedelta():
        return None
    lo, hi = today[-1][0] + timedelta(seconds=1), now - timedelta(seconds=1)
    # ora dedusă trebuie să cadă după ultimul eveniment local (toleranță 1 min); altfel diferența are altă cauză
    # (ex. pontări lipsă de mai devreme) și nu inventăm un eveniment
    if lo > hi or now - delta < lo - timedelta(minutes=1):
        return None
    return min(max(now - delta, lo), hi).replace(microsecond=0)


@dataclass
class Segment:
    start: datetime
    end: datetime
    kind: str            # WORK | REST
    over: bool = False   # REST peste pauza permisă pe zi


def day_segments(store: Store, d: date, now: datetime,
                 allowed_break: timedelta = BREAK) -> list[Segment]:
    """Intervalele zilei pentru cronologie. Ca în summarize_day, ultimul eveniment al
    unei zile trecute e plecarea (fără interval). Pauza permisă se consumă cumulat pe zi:
    partea care o depășește apare ca segment REST cu over=True."""
    evs = [e for e in store.events if e[0].date() == d]
    out: list[Segment] = []
    used = timedelta()
    for i, (t, k) in enumerate(evs):
        if i + 1 < len(evs):
            end = evs[i + 1][0]
        elif d == now.date():
            end = max(now, t)
        else:
            continue
        if end <= t:
            continue
        if k == WORK:
            out.append(Segment(t, end, WORK))
            continue
        ok = max(timedelta(), min(end - t, allowed_break - used))
        used += end - t
        if ok:
            out.append(Segment(t, t + ok, REST))
        if end - t > ok:
            out.append(Segment(t + ok, end, REST, over=True))
    return out


def month_summary(store: Store, year: int, month: int, now: datetime) -> list[DaySummary]:
    d = date(year, month, 1)
    out = []
    while d.month == month and d <= now.date():
        s = summarize_day(store, d, now)
        if s.target or s.worked or s.arrival:
            out.append(s)
        d += timedelta(days=1)
    return out


def balance(store: Store, start: date, end: date, now: datetime,
            carry_in: timedelta = timedelta()) -> timedelta:
    """Suma (lucrat − țintă) pe [start, end], plus orele de la început (carry_in)."""
    total = carry_in
    d = start
    while d <= end:
        s = summarize_day(store, d, now)
        total += s.diff
        d += timedelta(days=1)
    for p in store.prior.values():          # lunile dinainte de aplicație, încheiate în [start, end]
        if start <= p.until <= end:
            total += p.diff
    return total


def estimated_departure(store: Store, now: datetime, brk: timedelta = BREAK) -> datetime | None:
    """Ora la care se închid orele nete + pauza obligatorie (prezența = țintă + pauză,
    indiferent dacă pauza s-a luat sau nu), presupunând că lucrezi de acum încolo."""
    if not store.is_workday(now.date()) or store.current_status(now) is None:
        return None
    s = summarize_day(store, now.date(), now)
    return now + max(timedelta(), s.target - s.net) + max(timedelta(), brk - s.rested)   # pauza neluată încă


def schedule_text(start: str, target: timedelta, brk: timedelta, lang: str = "ro") -> tuple[str, str]:
    """('08:00–16:30', '8h lucru + 30 min pauză') pentru ora de început și ținta zilei."""
    try:
        h, m = (int(x) for x in start.split(":"))
        a = datetime(2000, 1, 1, h, m)
    except (ValueError, AttributeError):
        return "", ""
    end = a + target + brk
    tm = int(target.total_seconds() // 60)
    work = f"{tm // 60}h" + (f" {tm % 60}min" if tm % 60 else "")
    return f"{a:%H:%M}–{end:%H:%M}", tr("sched.detail", lang, work=work, brk=int(brk.total_seconds() // 60))


def fmt(td: timedelta, signed: bool = False) -> str:
    secs = int(td.total_seconds())
    sign = "-" if secs < 0 else ("+" if signed else "")
    secs = abs(secs)
    return f"{sign}{secs // 3600:02d}:{secs % 3600 // 60:02d}:{secs % 60:02d}"


def fmt_hm(td: timedelta, signed: bool = False) -> str:
    """H:MM (minute rotunjite în jos spre zero), pentru calendar și bilanț."""
    secs = int(td.total_seconds())
    sign = "-" if secs < 0 else ("+" if signed else "")
    secs = abs(secs)
    return f"{sign}{secs // 3600}:{secs % 3600 // 60:02d}"


# ---------- răspunsul serverului ----------

# Serverul răspunde cu starea cu MAJUSCULE pe prima linie (ex. „RESTING"), apoi
# „Time worked: HH:MM:SS". Căutarea e sensibilă la majuscule: „Time rested"
# din corp nu trebuie să treacă drept stare.
_STATE_RE = re.compile(r"\b(WORKING|RESTING|RESTED)\b")
_TIMES_RE = re.compile(r"Time worked:\s*(\d+):(\d{2}):(\d{2}).*?Time rested:\s*(\d+):(\d{2}):(\d{2})",
                       re.DOTALL)


def parse_server_state(text: str) -> str | None:
    """WORK / REST din răspunsul POST, altfel None."""
    m = _STATE_RE.search(text or "")
    if not m:
        return None
    return WORK if m.group(1) == "WORKING" else REST


_USER_RE = re.compile(r"^[\s*\-]*User:[ \t]*(.+?)[ \t]*$", re.M)


def parse_server_user(text: str) -> str:
    """Numele angajatului din răspunsul serverului (linia „User: ..."), sau ''."""
    m = _USER_RE.search(text or "")
    return " ".join(m.group(1).split())[:80] if m else ""


def parse_server_times(text: str) -> tuple[timedelta, timedelta] | None:
    """(lucrat, pauză) raportate de server, sau None."""
    m = _TIMES_RE.search(text or "")
    if not m:
        return None
    a = [int(x) for x in m.groups()]
    return (timedelta(hours=a[0], minutes=a[1], seconds=a[2]),
            timedelta(hours=a[3], minutes=a[4], seconds=a[5]))


# ---------- calendar și bilanț lunar ----------

@dataclass
class DayCell:
    day: date
    kind: str            # work | weekend | holiday | concediu | liber | legal
    summary: DaySummary
    future: bool         # după azi
    counted: bool        # se afișează în calendar/tabel (start <= zi <= azi, azi în curs)
    missing: bool        # zi lucrătoare trecută, fără niciun eveniment
    closed: bool = False # zi încheiată (înainte de azi): doar acestea intră în totaluri

    @property
    def diff(self) -> timedelta:
        return self.summary.diff if self.counted else timedelta()


def day_cell(store: Store, d: date, now: datetime, start: date) -> DayCell:
    s = summarize_day(store, d, now)
    if store.is_prior(d):
        return DayCell(d, "prior", s, False, False, False)
    no_target = store.target_for(d) <= timedelta()
    if no_target and d.weekday() >= 5:
        kind = "weekend"
    elif d in ro_holidays(d.year):
        kind = "holiday"
    elif d in store.days_off:
        kind = store.days_off[d].lower()
    elif no_target:
        kind = "weekend"
    else:
        kind = "work"
    future = d > now.date()
    counted = start <= d <= now.date()
    missing = counted and d < now.date() and s.target > timedelta() and s.arrival is None
    return DayCell(d, kind, s, future, counted, missing, closed=counted and d < now.date())


@dataclass
class MonthReport:
    year: int
    month: int
    cells: list[DayCell]
    worked: timedelta
    target: timedelta
    diff: timedelta
    concediu: int
    liber: int
    holidays: int        # sărbători legale căzute în zile lucrătoare
    missing: int         # zile lucrătoare fără pontaj (țin −8h)
    carried: timedelta   # ore +/− reportate din luna trecută
    final: timedelta
    prior: Prior | None = None   # ore dinainte de aplicație pentru luna asta (incluse în worked/target/diff)


def default_start(store: Store, start_date: str, now: datetime) -> date:
    if start_date:
        return date.fromisoformat(start_date)
    return store.events[0][0].date() if store.events else now.date()


def month_report(store: Store, year: int, month: int, now: datetime,
                 start: date, carry_in: timedelta = timedelta()) -> MonthReport:
    first = date(year, month, 1)
    cells: list[DayCell] = []
    d = first
    while d.month == month:
        cells.append(day_cell(store, d, now, start))
        d += timedelta(days=1)
    prev_end = min(first - timedelta(days=1), now.date() - timedelta(days=1))    # fără ziua de azi, neîncheiată
    carried = balance(store, start, prev_end, now, carry_in) if first > start else carry_in
    counted = [c for c in cells if c.counted and c.closed]     # ziua de azi, neterminată, nu intră în totaluri
    worked = sum((c.summary.worked for c in counted), timedelta())
    target = sum((c.summary.target for c in counted), timedelta())
    diff = sum((c.diff for c in counted), timedelta())
    p = store.prior.get(f"{year:04d}-{month:02d}")
    if p is not None and p.until < start:
        p = None                                    # înainte de data de start: nu se numără
    if p is not None:
        worked, target, diff = worked + p.worked, target + p.target, diff + p.diff
    return MonthReport(
        year, month, cells, worked, target, diff,
        concediu=sum(1 for c in cells if c.kind == "concediu"),
        liber=sum(1 for c in cells if c.kind in ("liber", "legal")),
        holidays=sum(1 for c in cells if c.kind == "holiday"),
        missing=sum(1 for c in counted if c.missing),
        carried=carried, final=carried + diff, prior=p)


def report_csv(r: MonthReport, employee: str = "", lang: str = "ro") -> str:
    """CSV (separator ';', ca să se deschidă direct în Excel RO). Antetele și etichetele după `lang`."""
    import io
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    t = lambda k, **kw: tr(k, lang, **kw)
    if employee:
        w.writerow([t("csv.employee"), employee])
        w.writerow([])
    w.writerow(t("csv.head").split(";"))
    for c in r.cells:
        s = c.summary
        w.writerow([c.day.isoformat(), c.kind,
                    f"{s.arrival:%H:%M}" if s.arrival else "",
                    f"{s.departure:%H:%M}" if s.departure else "",
                    fmt_hm(s.worked) if s.arrival else "",
                    fmt_hm(s.rested) if s.arrival else "",
                    fmt_hm(s.target) if c.counted else "",
                    fmt_hm(c.diff, True) if c.counted else ""])
    if r.prior is not None:
        w.writerow([t("csv.prior", d=r.prior.until.isoformat()), "", "", "",
                    fmt_hm(r.prior.worked), "", fmt_hm(r.prior.target), fmt_hm(r.prior.diff, True)])
    w.writerow([])
    for label, val in [(t("csv.worked"), fmt_hm(r.worked)), (t("csv.target"), fmt_hm(r.target)),
                       (t("csv.diff"), fmt_hm(r.diff, True)), (t("csv.vac"), r.concediu),
                       (t("csv.off"), r.liber), (t("csv.hol"), r.holidays),
                       (t("csv.missing"), r.missing),
                       (t("csv.carried"), fmt_hm(r.carried, True)),
                       (t("csv.total"), fmt_hm(r.final, True))]:
        w.writerow([label, val])
    return buf.getvalue()


# ---------- concediu ----------

def vacation_summary(store: Store, year: int, today: date, entitled_days: int,
                     carried_days: int, used_before: int = 0) -> dict:
    """Zilele de CONCEDIU din an căzute pe zile lucrătoare (LIBER nu se numără).
    used_before = zile deja luate înainte să folosești aplicația (le-ai trecut la setup)."""
    used, planned = used_before, 0
    for d, k in store.days_off.items():
        if k != "CONCEDIU" or d.year != year or not store.is_workday_ignoring_off(d):
            continue
        if d <= today:
            used += 1
        else:
            planned += 1
    return {"year": year, "entitled": entitled_days, "carried": carried_days,
            "used": used, "planned": planned,
            "remaining": entitled_days + carried_days - used - planned}


def vacation_accrued(entitled_days: float, year: int, today: date) -> float:
    """Concediu acumulat în `year` până la `today` inclusiv, proporțional cu zilele trecute din an
    (21/an ≈ 1,75 pe lună). Anii trecuți = tot dreptul, anii viitori = 0. Rotunjit la 0,1 zile."""
    first, last = date(year, 1, 1), date(year, 12, 31)
    if today >= last:
        return float(entitled_days)
    if today < first:
        return 0.0
    days_in_year = (last - first).days + 1
    return round(entitled_days * ((today - first).days + 1) / days_in_year, 1)


# ---------- config ----------

DEFAULT_CONFIG = {
    "url": "",                  # se completează din Setări (comanda curl); fără token în cod
    "method": "POST",
    "headers": {},
    "body": "",
    "start_date": "",           # de la ce zi se adună orele +/− (gol = prima zi cu evenimente)
    "carry_in_min": 0,           # ore de recuperat (−) sau în plus (+) la început, în minute
    "target_min": 480,          # țintă netă pe zi, minute
    "week_target_min": None,    # 7 valori (L..D) în minute; None = [target_min]*5 + [0, 0]
    "vacation_days_per_year": 21,
    "vacation_carryover_days": 0,
    "vacation_used_before": 0,       # zile deja luate înainte de aplicație, în anul de mai jos
    "vacation_used_before_year": 0,
    "locked_months": [],        # luni închise, "AAAA-LL"
    "remind_start_on": True,
    "remind_start": "08:30",
    "remind_end_on": True,
    "remind_end": "16:45",
    "idle_on": False,
    "idle_min": 15,
    "break_min": 30,            # pauză obligatorie pe zi, minute (prezența = țintă + pauză)
    "setup_done": False,        # False = la prima rulare se arată ecranul de bun venit        # apare în topbar, raport PDF și export CSV
    "work_start": "08:00",     # începutul programului (afișat ca 08:00–16:30)
    "late_limit_min": 60,       # sosire flexibilă: peste 60 min după work_start trebuie anunțat
    "remind_break_on": True,    # memento dacă nu s-a luat pauza
    "remind_break": "13:00",
    "remind_done_on": True,     # notificare când ai lucrat ținta zilei (8 h)
    "end_day_on": True,         # pauză după end_day_min lucrate = final de zi: bilanț + „Seară bună / Weekend / Concediu plăcut”
    "end_day_min": 465,         # 7:45
    "break_warn_on": True,      # notificare după break_warn_min lucrate dacă pauza obligatorie nu e luată complet ("Mai ai X minute de pauză")
    "break_warn_min": 420,      # 7:00
    "over_notify_on": True,     # notificare la fiecare oră recuperată azi + „Ești la zi!” când totalul ajunge la 0
    "notify_style": "pontix",   # notificări: "pontix" (cardul din colț) / "windows" (notificarea Windows) / "off" (decis 17.12.2026)
    "hotkey_on": True,          # scurtătură globală Ctrl+Alt+Shift+P → popup „Pontezi acum?" (confirmare Da/Nu)
    "update_check": True,       # verificare zilnică de actualizări (GitHub Releases)
    "frames": True,             # chenare la plăci (False = plăci transparente, fără fundal și margine)
    "update_last_check": "",    # ISO date: ultima verificare
    "update_notified": "",      # ISO date: ultima notificare „versiune nouă gata”
    "autostart": False,
    "pause_popup": True,
    "popup_repeat_min": 10,
    "switch_cooldown_s": 120,   # serverul permite o comutare la cel puțin 2 minute
    "dry_run": False,           # True = nu trimite POST către server
    "lang": "ro",               # limba interfeței, notificărilor și rapoartelor: "ro" | "en"
}


def load_config(folder: Path) -> dict:
    p = folder / "config.json"
    if not p.exists():
        folder.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(DEFAULT_CONFIG, indent=2), encoding="utf-8")
    raw = json.loads(p.read_text(encoding="utf-8-sig"))
    if "opening_balance_min" in raw:                    # nume vechi al cheii
        raw.setdefault("carry_in_min", raw["opening_balance_min"])
        del raw["opening_balance_min"]
    if "setup_done" not in raw:                         # config existent și deja folosit: fără ecran de bun venit
        raw["setup_done"] = bool(raw.get("url")) or bool(raw.get("dry_run"))
    return {**DEFAULT_CONFIG, **raw}


def save_config(folder: Path, cfg: dict) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "config.json").write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")


# ---------- comanda curl ----------

class CurlError(ValueError):
    """Eroare la analiza curl; `key` = cheia din i18n.py pentru mesajul tradus (str(e) rămâne în română)."""
    def __init__(self, message: str, key: str = "") -> None:
        super().__init__(message)
        self.key = key


_VALUE_OPTS = {"-X": "method", "--request": "method", "-H": "header", "--header": "header",
               "-d": "data", "--data": "data", "--data-raw": "data", "--data-binary": "data",
               "--data-urlencode": "data", "--url": "url", "-b": "cookie", "--cookie": "cookie",
               "-A": "ignore", "--user-agent": "ignore", "-u": "ignore", "--user": "ignore",
               "-e": "ignore", "--referer": "ignore", "-m": "ignore", "--max-time": "ignore",
               "--connect-timeout": "ignore", "-o": "ignore", "--output": "ignore"}


def parse_curl(text: str) -> dict:
    """Extrage url, method, headers, body dintr-o comandă curl (bash sau cmd Windows)."""
    import shlex
    text = (text or "").strip()
    if not text:
        raise CurlError("Comanda curl e goală.", "curl.empty")
    if "^\"" in text or "^\n" in text or "^\r" in text:        # cmd.exe: ^ e escape
        text = re.sub(r"\^(.)", r"\1", text, flags=re.S)
    text = re.sub(r"\\\r?\n", " ", text)                       # continuări bash
    try:
        toks = shlex.split(text)
    except ValueError:
        raise CurlError("Ghilimele neînchise în comanda curl.", "curl.quotes")
    if toks and toks[0].lower() in ("curl", "curl.exe"):
        toks = toks[1:]
    url, method, headers, body = "", "", {}, ""
    i = 0
    while i < len(toks):
        t = toks[i]
        opt, val = t, None
        if t.startswith("--") and "=" in t:
            opt, val = t.split("=", 1)
        kind = _VALUE_OPTS.get(opt)
        if kind:
            if val is None:
                i += 1
                val = toks[i] if i < len(toks) else ""
            if kind == "method":
                method = val.upper()
            elif kind == "header":
                name, _, v = val.partition(":")
                if name.strip():
                    headers[name.strip()] = v.strip()
            elif kind == "cookie":
                headers["Cookie"] = val
            elif kind == "data":
                body = val if not body else body + "&" + val
            elif kind == "url":
                url = val
        elif t.startswith("-") and len(t) > 1:
            pass                                               # flag fără valoare (-s, -k, -L ...)
        elif not url:
            url = t
        i += 1
    if not re.match(r"^https?://\S+$", url):
        raise CurlError("Nu am găsit un URL http(s) în comanda curl.", "curl.nourl")
    return {"url": url, "method": method or "POST", "headers": headers, "body": body}


def mask_url(url: str) -> str:
    """Pentru afișare: gazda, fără cale și fără token."""
    from urllib.parse import urlparse
    if not url:
        return ""
    p = urlparse(url)
    return f"{p.scheme}://{p.netloc}" + ("/…/•••" if (p.path.strip("/") or p.query) else "")
