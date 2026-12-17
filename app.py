"""Pontix: icon în system tray (pystray) + fereastră web (pywebview, WebView2).

Rulare:  pythonw app.py            (fără consolă)
         python app.py --dry-run   (nu trimite POST către server)
         pythonw app.py --tray     (doar icon în tray, fără fereastră; folosit la pornirea cu Windows)
"""
from __future__ import annotations

import hashlib
import html
import json
import os
import sys
import threading
import time
import traceback
from datetime import date, datetime
from pathlib import Path



def _early_crash(text: str) -> None:
    """Eroare înainte ca aplicația să apuce să pornească (ex. antivirusul încă scanează fișierele noi).
    Se scrie în %TEMP%\\pontix-error.log, fiindcă folderul de date nu există încă."""
    try:
        with (Path(os.environ.get("TEMP", ".")) / "pontix-error.log").open("a", encoding="utf-8") as f:
            f.write(text + "\n")
    except Exception:
        pass
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(
            0, "Pontix nu a putut porni.\n\nDacă tocmai ai copiat sau descărcat aplicația, antivirusul "
               "poate încă să-i scaneze fișierele. Așteaptă să termine scanarea (câteva secunde) și "
               "pornește din nou.\n\n" + text[-1200:], "Pontix", 0x10)
    except Exception:
        pass
    sys.exit(1)


try:
    import pystray
    import webview
    from PIL import Image, ImageDraw

    import autostart
    import datadir
    import hotkey
    import i18n
    import idle
    import memtrim
    import single
    import toast
    from controller import Controller
    from core import REST, WORK, load_config, save_config
    from idle import IdleTracker
    import updater
    from update_service import UpdateService
    from version import APP, REPO, VERSION
    import webbrowser
except Exception:
    _early_crash(traceback.format_exc())

DRY_RUN = "--dry-run" in sys.argv
START_HIDDEN = "--tray" in sys.argv
APPDATA_FOLDER = datadir.appdata_folder(os.environ.get("APPDATA"))
FOLDER = datadir.resolve(os.environ.get("PONTAJ_DATA"), bool(getattr(sys, "frozen", False)),
                         Path(sys.executable), APPDATA_FOLDER)
_BASE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "web"
INDEX = Path(os.environ["PONTAJ_INDEX"]) if os.environ.get("PONTAJ_INDEX") else _BASE / "index.html"
POPUP = Path(os.environ["PONTAJ_POPUP"]) if os.environ.get("PONTAJ_POPUP") else _BASE / "popup.html"
TOAST = _BASE / "toast.html"
REPORT = Path(os.environ["PONTAJ_REPORT"]) if os.environ.get("PONTAJ_REPORT") else _BASE / "report.html"
REPO_URL = f"https://github.com/{REPO}"
REPORT_PLACEHOLDER = "/*__REPORT_DATA__*/null"
COLORS = {WORK: "#22a455", REST: "#f0920d", None: "#8a929e"}
POPUP_SIZE = (440, 390)
MIN_SIZE = (820, 600)          # fereastra principală: se deschide la dimensiunea minimă; o poți mări


def config_lang() -> str:
    """Limba din config.json, citită direct (pentru mesaje afișate înainte să existe Controller-ul)."""
    try:
        return i18n.norm_lang(json.loads((FOLDER / "config.json").read_text(encoding="utf-8-sig")).get("lang"))
    except Exception:
        return i18n.DEFAULT_LANG


def session_ending() -> bool:
    """True cât timp Windows oprește/repornește/deconectează sesiunea (SM_SHUTTINGDOWN)."""
    try:
        import ctypes
        return bool(ctypes.windll.user32.GetSystemMetrics(0x2000))
    except Exception:
        return False


def make_icon(color: str) -> Image.Image:
    """Bulină plină în culoarea stării (verde = lucru, galben = pauză, gri = nimic), 64 px.
    Desenată la 256 px și micșorată, ca marginea să fie netedă în taskbar."""
    img = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    ImageDraw.Draw(img).ellipse((16, 16, 240, 240), fill=color, outline=(0, 0, 0, 90), width=10)
    return img.resize((64, 64), Image.LANCZOS)


def log_error(text: str) -> None:
    try:
        FOLDER.mkdir(parents=True, exist_ok=True)
        with (FOLDER / "error.log").open("a", encoding="utf-8") as f:
            f.write(text + "\n")
    except Exception:
        pass


class Api:
    """Metodele publice sunt apelate din JavaScript. Starea stă în atribute cu _."""

    def __init__(self, ui: "Ui") -> None:
        self._ui = ui
        self._c = ui.c

    def state(self):
        return self._c.state()

    def toggle(self):
        r = self._c.toggle()
        if r.get("ok"):                     # notificare Windows la orice pontare (buton din Azi sau Ctrl+Alt+Shift+P)
            self._ui.punch_feedback(r)
        self._ui.end_of_day(r)
        self._ui.refresh_tray()
        return r

    def month(self, year, month):
        return self._c.month(int(year), int(month))

    def day(self, iso):
        return self._c.day(iso)

    def add_event(self, iso_dt, kind):
        r = self._c.add_event(iso_dt, kind)
        self._ui.refresh_tray()
        return r

    def delete_event(self, iso_dt):
        r = self._c.delete_event(iso_dt)
        self._ui.refresh_tray()
        return r

    def set_day_off(self, iso, kind):
        return self._c.set_day_off(iso, kind or None)

    def finish_setup(self, curl, carry_in_min, vacation_days=None, vacation_left=None, test_mode=False, start_with_windows=None):
        r = self._c.finish_setup(curl, carry_in_min, vacation_days, vacation_left, bool(test_mode),
                                 None if start_with_windows is None else bool(start_with_windows))
        if r.get("ok"):
            if start_with_windows is not None:        # scrie/șterge intrarea Run\Pontix (fără administrator)
                try:
                    autostart.sync(bool(start_with_windows))
                except OSError:
                    r["warning"] = self._c._t("warn.autostart_setup")
            self._ui.refresh_tray()
        return r

    def prior_list(self):
        return self._c.prior_list()

    def prior_suggest(self, month, until_iso=""):
        return self._c.prior_suggest(month, until_iso)

    def set_prior(self, month, until_iso, worked_min, target_min=None):
        return self._c.set_prior(month, until_iso, worked_min, target_min)

    def delete_prior(self, month):
        return self._c.delete_prior(month)

    def set_note(self, iso, text):
        return self._c.set_note(iso, text)

    def dashboard(self):
        return self._c.dashboard()

    def year(self, y):
        return self._c.year(int(y))

    def lock_month(self, y, m):
        return self._c.lock_month(int(y), int(m))

    def unlock_month(self, y, m):
        return self._c.unlock_month(int(y), int(m))

    def open_report(self, y, m):
        try:
            y, m = int(y), int(m)
            if not REPORT.exists():
                return {"ok": False, "error": self._c._t("err.report_tpl")}
            html = REPORT.read_text(encoding="utf-8")
            data = json.dumps(self._c.report_data(y, m), ensure_ascii=False).replace("</", "<\\/")
            out = Path(os.environ.get("TEMP") or Path.home()) / f"pontaj-raport-{y}-{m:02d}.html"
            out.write_text(html.replace(REPORT_PLACEHOLDER, data), encoding="utf-8")
            os.startfile(str(out))
            return {"ok": True}
        except Exception as e:           # fără URL/token în mesaj sau log
            log_error(traceback.format_exc())
            return {"ok": False, "error": self._c._t("err.report_open", t=type(e).__name__)}

    # ---- popup inactivitate ----
    def popup_info(self):
        lang = self._c.lang                  # popup-ul își ia limba de aici (se schimbă fără repornire)
        if self._ui.popup_mode == "confirm":
            return {"mode": "confirm", "idle_from": "", "idle_to": "", "idle_min": 0, "lang": lang}
        ev = self._ui.idle_event
        if self._ui.popup_mode == "idle" and ev:
            a, b = ev["idle_from"], ev["idle_to"]
            return {"mode": "idle", "idle_from": f"{a:%H:%M}", "idle_to": f"{b:%H:%M}",
                    "idle_min": int(ev["minutes"]), "lang": lang}
        return {"mode": "pause", "idle_from": "", "idle_to": "", "idle_min": 0, "lang": lang}

    def idle_resolve(self, choice):
        ev, r = self._ui.idle_event, {"ok": True}
        if choice == "rest_local" and ev:
            r = self._c.mark_idle_as_rest(ev["idle_from"], ev["idle_to"])
            self._ui.refresh_tray()
        self._ui.finish_idle()
        return r

    # ---- confirmare pontare (scurtătura globală) ----
    def confirm_toggle(self):
        """„Da" din popup-ul de confirmare: abia acum se face pontarea (la fel ca butonul din Azi)."""
        if self._ui.popup_mode != "confirm":
            return {"ok": False, "error": self._c._t("err.confirm_expired")}
        r = self.toggle()
        if r.get("ok"):
            # confirmarea (decis 17.12): bifa rămâne ~1,5 s în fereastră; notificarea Windows o trimite deja toggle()
            seq = self._ui.confirm_seq
            threading.Timer(1.6, lambda: self._ui.finish_confirm_if(seq)).start()
        return r

    def confirm_cancel(self):
        self._ui.finish_confirm()
        return {"ok": True}

    # ---- limbă ----
    def set_lang(self, code):
        """Salvează limba ("ro" | "en") imediat; tray-ul, titlurile ferestrelor și notificările o preiau fără repornire."""
        r = self._c.set_lang(code)
        if r.get("ok"):
            self._ui.apply_lang()
        return r

    # ---- setări ----
    def settings(self):
        s = self._c.settings()
        try:
            s["autostart_real"] = autostart.is_enabled()
        except OSError:
            s["autostart_real"] = None
        return s

    def analyze_curl(self, text):
        return self._c.analyze_curl(text)

    def save_settings(self, payload):
        r = self._c.save_settings(payload)
        if r.get("ok"):
            try:
                autostart.sync(bool(payload.get("autostart")))
            except OSError:
                r["warning"] = self._c._t("warn.autostart")
            self._ui.apply_hotkey()
            self._ui.apply_lang()
        return r

    # ---- actualizări ----
    def update_status(self):
        return self._ui.updates.status()

    def update_check_now(self):
        """Verificare forțată (sincron, cu timeout-uri); descarcă dacă există o versiune mai nouă."""
        try:
            return self._ui.updates.check_and_stage(datetime.now())
        except Exception:
            log_error(traceback.format_exc())
            return {"current": VERSION, "latest": None, "staged": None, "state": "eroare",
                    "message": self._c._t("upd.check_failed")}

    def update_apply_now(self):
        return self._ui.apply_update()

    # ---- Ajutor › Despre ----
    def about(self):
        """Versiunea, linkul proiectului, licența și componentele (din LICENSE/NOTICE livrate cu aplicația)."""
        def read(name):
            try:
                return (_BASE.parent / name).read_text(encoding="utf-8")
            except OSError:
                return ""
        return {"app": APP, "version": VERSION, "repo_url": REPO_URL, "license": read("LICENSE"),
                "notice": read("NOTICE"), "data_dir": str(FOLDER)}

    def open_repo(self):
        """Deschide doar pagina proiectului (adresă fixă, nu primită din pagină)."""
        try:
            webbrowser.open(REPO_URL)
            return {"ok": True}
        except Exception:
            log_error(traceback.format_exc())
            return {"ok": False}

    def open_data_folder(self):
        try:
            os.startfile(str(FOLDER))
            return {"ok": True}
        except OSError:
            log_error(traceback.format_exc())
            return {"ok": False}

    # ---- popup pauză ----
    def close_popup(self):
        self._ui.close_popup()

    # ---- notificarea Pontix (toast.html) ----
    def toast_hide(self):
        self._ui.hide_toast()

    def toast_open(self):
        self._ui.hide_toast()
        self._ui.show()

    def popup_toggle(self):
        r = self.toggle()
        self._ui.close_popup()
        return r

    def export_csv(self, year, month):
        year, month = int(year), int(month)
        dlg = getattr(webview, "FileDialog", None)
        mode = dlg.SAVE if dlg else webview.SAVE_DIALOG
        path = self._ui.window.create_file_dialog(
            mode, save_filename=f"pontaj-{year}-{month:02d}.csv", file_types=("CSV (*.csv)",))
        if not path:
            return {"ok": False}
        path = path if isinstance(path, str) else path[0]
        return self._c.export_csv(year, month, path)


class Ui:
    def __init__(self) -> None:
        cfg = load_config(FOLDER)
        self.c = Controller(FOLDER, cfg, force_dry=DRY_RUN)
        if cfg["autostart"]:                 # reface calea dacă exe-ul a fost mutat
            try:
                autostart.enable()
            except OSError:
                pass
        self.updates = UpdateService(self.c)
        self.quitting = False
        self.notified: set[tuple[date, str]] = set()
        self.popup_visible = False
        self.window_visible = not START_HIDDEN     # fereastra principală pe ecran (pentru instalarea automată a actualizării)
        self.popup_next = 0.0
        self.popup_mode = "pause"
        self.confirm_seq = 0                       # crește la fiecare deschidere a confirmării (Ctrl+Alt+Shift+P)
        self.idle_event: dict | None = None
        self.idle_tracker: IdleTracker | None = None
        self._icon_color = None
        self._icon_next = 0.0          # când retrimitem imaginea bulinei (vezi refresh_tray)
        self._icon_started = time.time()
        self._icon_title = None
        self.hotkey: "hotkey.GlobalHotkey | None" = None
        self.window = webview.create_window(
            self._win_title(), url=str(INDEX), js_api=Api(self),
            width=MIN_SIZE[0], height=MIN_SIZE[1], min_size=MIN_SIZE,   # pornește la dimensiunea minimă (17.12) background_color="#f4f5f7",
            hidden=START_HIDDEN)
        self.window.events.closing += self._on_closing
        self.window.events.loaded += lambda: self._trim_later(self.window, lambda: not self.window_visible)
        # Popup-ul se creează O SINGURĂ DATĂ, ascuns, și apoi doar se arată/ascunde.
        # (Ferestrele create după ce prima a fost distrusă rămâneau fără punte JS.)
        self.popup = webview.create_window(
            self._t("win.popup"), url=str(POPUP), js_api=Api(self), width=POPUP_SIZE[0],
            height=POPUP_SIZE[1], resizable=False, on_top=True, hidden=True,
            background_color="#181c22", **self._popup_pos())
        self.popup.events.closing += self._on_popup_closing
        self.popup.events.loaded += lambda: self._trim_later(self.popup, lambda: not self.popup_visible)
        # notificarea Pontix: tot o singură fereastră, „vizibilă” dar în afara ecranului (altfel WebView2 nu desenează);
        # se mută în colț fără să ia focusul (toast.py). Fără buton în taskbar / Alt+Tab.
        self.toast = webview.create_window(
            "Pontix", url=str(TOAST), js_api=Api(self), width=toast.SIZE[0], height=toast.SIZE[1],
            resizable=False, frameless=True, easy_drag=False, on_top=True, focus=False,
            shadow=True, background_color="#161a20", x=toast.OFF, y=toast.OFF)
        self._toast_hwnd = 0
        self._toast_lock = threading.Lock()
        self._fg_before = 0
        self.toast.events.before_show += self._toast_prepare
        self.toast.events.shown += self._toast_shown
        self.toast.events.loaded += lambda: self._trim_later(self.toast, lambda: not toast.is_shown(self._toast_hwnd))
        # textele meniului sunt funcții: se recitesc la fiecare deschidere, deci schimbarea limbii se vede imediat
        self.icon = pystray.Icon("pontix", make_icon(COLORS[None]), "Pontix", pystray.Menu(
            pystray.MenuItem(lambda item: self._t("tray.show"), lambda: self.show(), default=True),
            pystray.MenuItem(lambda item: self._t("tray.toggle"), lambda: self.tray_toggle()),
            pystray.MenuItem(lambda item: self._t("tray.quit"), lambda: self.quit()),
        ))

    # ---- limbă ----
    def _t(self, key: str, **kw) -> str:
        return i18n.tr(key, self.c.lang, **kw)

    def _win_title(self) -> str:
        return "Pontix" + (self._t("win.test") if DRY_RUN else "")

    def apply_lang(self) -> None:
        """După schimbarea limbii: titlurile ferestrelor, meniul și titlul din tray, mesajele următoare."""
        for w, title in ((self.window, self._win_title()), (self.popup, self._t("win.popup"))):
            try:
                w.set_title(title)
            except Exception:
                log_error(traceback.format_exc())
        self._icon_title = None
        try:
            self.icon.update_menu()
        except Exception:
            log_error(traceback.format_exc())
        self.refresh_tray()

    # ---- fereastră ----
    def _allow_close(self) -> bool:
        """True dacă închiderea trebuie lăsată să treacă: ieșire din aplicație SAU Windows se oprește /
        repornește / deconectează (altfel aplicația ascunsă în tray blochează restartul)."""
        if self.quitting:
            return True
        if session_ending():
            self.quitting = True
            t = threading.Timer(3.0, lambda: os._exit(0))     # datele sunt scrise la fiecare eveniment
            t.daemon = True
            t.start()
            return True
        return False

    def _on_closing(self):
        if self._allow_close():
            return True
        self.window.hide()
        self.window_visible = False
        self._trim_later(self.window, lambda: not self.window_visible)
        return False

    def _trim_later(self, w, still_hidden, delay: float = 3.0) -> None:
        """Fereastra ascunsă: WebView2 eliberează memoria și pagina e suspendată (memtrim), dacă e tot ascunsă peste `delay` s."""
        def run():
            if still_hidden() and not self.quitting:
                memtrim.low(w)
        t = threading.Timer(delay, run)
        t.daemon = True
        t.start()

    def show(self) -> None:
        memtrim.normal(self.window)
        self.window.show()
        self.window.restore()
        self.window_visible = True

    def quit(self) -> None:
        self.quitting = True
        # Plasă de siguranță: dacă oprirea normală se blochează (WebView2, pystray), proces închis forțat.
        # Datele sunt scrise la fiecare eveniment, deci nu se pierde nimic.
        t = threading.Timer(3.0, lambda: os._exit(0))
        t.daemon = True
        t.start()
        try:
            self.icon.stop()
        except Exception:
            log_error(traceback.format_exc())
        for w in (self.toast, self.popup, self.window):
            try:
                w.destroy()
            except Exception:
                log_error(traceback.format_exc())

    def tray_toggle(self) -> None:
        r = self.c.toggle()
        if r.get("ok"):
            self.punch_feedback(r)
        if not r.get("ok"):
            self.notify("alert", "alert", self._t("ntf.error"), sub=r.get("error") or self._t("ntf.error"), important=True)
            if r.get("need_setup"):
                self.show()
        self.end_of_day(r)
        self.refresh_tray()

    def end_of_day(self, r: dict) -> None:
        """Pauză după ≥ 7:45 lucrate: notificare cu bilanțul zilei + „Seară bună / Weekend / Concediu plăcut”."""
        # + serverul s-a resetat azi (lucrat 0:00 de 2 ori): o singură notificare pe zi, orele rămân cele din Pontix
        if r.get("ok") and r.get("server_reset"):
            self.notify("info", "info", self._t("ntf.lbl_server"), sub=r["server_reset"])
        if r.get("ok") and r.get("end_of_day"):
            s = r.get("state") or {}
            self.notify("work", "star", self._t("ntf.lbl_day"), self._hm(s.get("worked_s")), r["end_of_day"])

    # ---- notificări: cardul Pontix + notificarea Windows (rămâne în Centrul de notificări) ----
    @staticmethod
    def _hm(sec) -> str:
        sec = max(0, int(sec or 0))
        return f"{sec // 3600}:{sec % 3600 // 60:02d}"

    def notify(self, kind: str, icon: str, label: str, big: str = "", sub: str = "", *,
               sub_html: bool = False, plain: str | None = None, important: bool = False) -> None:
        """kind: work (verde) / rest (portocaliu) / alert (roșu) / info (albastru); big = valoarea mare (ora, durata).
        Nu blochează: rulează pe un fir separat. Apare UNA singură, după setarea notify_style (pontix / windows / off);
        dacă cardul Pontix nu poate fi arătat, pleacă în locul lui notificarea Windows."""
        style = self.c.cfg.get("notify_style", "pontix")       # Setări › Mementouri › Notificări (una singură, sau deloc)
        if style == "off" and important:                       # pontare eșuată: se arată oricum, altfel trece neobservată
            style = "pontix"
        if self.quitting or style == "off":
            return
        body = plain if plain is not None else sub
        title = f"{label} · {big}" if big else label
        if style == "windows":
            threading.Thread(target=self._win_notify, args=(body or label, title), daemon=True).start()
            return
        data = toast.payload(kind, icon, label, big, sub, sub_html)
        threading.Thread(target=self._notify_run, args=(data, title, body or label), daemon=True).start()

    def _win_notify(self, body: str, title: str) -> None:
        if self.quitting:
            return
        try:
            self.icon.notify(body, title)
        except Exception:
            log_error(traceback.format_exc())

    def _notify_run(self, data: dict, title: str, body: str) -> None:
        shown = False
        with self._toast_lock:                     # mai multe deodată: fiecare rămâne măcar 2,5 s, ultimul tot timpul
            try:
                if not self._toast_hwnd:
                    self._toast_hwnd = toast.hwnd_of(self.toast)
                    toast.prepare(self._toast_hwnd)
                memtrim.normal(self.toast)
                if self._toast_hwnd and self.toast.evaluate_js(toast.js_call(data)):
                    shown = toast.show_noactivate(self._toast_hwnd)
            except Exception:
                log_error(traceback.format_exc())
            if shown:
                time.sleep(2.5)
        if not shown:                              # cardul n-a putut fi arătat: măcar notificarea Windows
            self._win_notify(body, title)

    def hide_toast(self) -> None:
        toast.hide(self._toast_hwnd)
        memtrim.low(self.toast, suspend=False)       # rămâne „vizibilă” în afara ecranului: doar memorie redusă

    def _toast_prepare(self) -> None:
        self._toast_hwnd = toast.hwnd_of(self.toast)
        toast.prepare(self._toast_hwnd)

    def _toast_shown(self) -> None:
        """La pornire pywebview activează fereastra (în afara ecranului): focusul se dă înapoi
        ferestrei principale (dacă e afișată) sau programului care îl avea înainte."""
        back = self._fg_before
        if self.window_visible:
            back = toast.hwnd_of(self.window) or back
        toast.give_focus_back(self._toast_hwnd, back)

    # ---- popup pauză ----
    @staticmethod
    def _popup_pos() -> dict:
        try:                                  # centrul monitorului principal (coordonate logice)
            scr = webview.screens[0]
            return {"x": scr.x + (scr.width - POPUP_SIZE[0]) // 2,
                    "y": scr.y + (scr.height - POPUP_SIZE[1]) // 2}
        except Exception:
            return {}

    def open_popup(self) -> None:
        pos = self._popup_pos()
        if pos:
            self.popup.move(pos["x"], pos["y"])
        try:
            # cardul potrivit se pune ÎNAINTE de afișare (altfel Windows arată o clipă ce rămăsese în fereastra ascunsă)
            # + animația de intrare la fiecare deschidere
            memtrim.normal(self.popup)                   # pornește din nou pagina suspendată (altfel evaluate_js nu rulează)
            self.popup.evaluate_js(f"openAs('{self.popup_mode}')")
        except Exception:
            pass
        self.popup.show()
        self.popup_visible = True

    def _hide_popup(self) -> None:
        """Golește fereastra, apoi o ascunde: la următoarea afișare nu mai apare o clipă conținutul vechi.
        Pe un fir separat: evaluate_js așteaptă firul ferestrei, iar evenimentul „closing” (X) rulează chiar pe el."""
        def run():
            try:
                self.popup.evaluate_js("hideAll()")
                time.sleep(0.06)                             # un cadru ca pagina goală să fie desenată înainte de ascundere
            except Exception:
                pass
            if self.popup_visible:                           # redeschisă între timp (ex. scurtătura apăsată imediat)
                try:
                    self.popup.evaluate_js(f"openAs('{self.popup_mode}')")
                except Exception:
                    pass
                return
            try:
                self.popup.hide()
            except Exception:
                log_error(traceback.format_exc())
            self._trim_later(self.popup, lambda: not self.popup_visible)
        threading.Thread(target=run, daemon=True).start()

    def close_popup(self) -> None:
        """Ascunde popup-ul (X, „Mai târziu", „Începe lucrul") și programează reapariția."""
        if self.popup_mode == "idle":        # X / „Mai târziu" = rămâne cum era (lucrat)
            self.finish_idle()
            return
        if self.popup_mode == "confirm":     # X = „Nu"
            self.finish_confirm()
            return
        if self.popup_visible:
            self.popup_visible = False
            self.popup_next = time.time() + self.c.state()["popup_repeat_min"] * 60
        self._hide_popup()

    # ---- scurtătura globală: popup de confirmare Da/Nu ----
    def apply_hotkey(self) -> None:
        """Pornește / oprește scurtătura globală după setarea „hotkey_on”. Nu trimite nimic la server."""
        want = bool(self.c.cfg.get("hotkey_on", True))
        if want and self.hotkey is None:
            hk = hotkey.GlobalHotkey(self.request_confirm)
            if hk.start():
                self.hotkey = hk
            else:
                log_error(f"Scurtătura {hotkey.DEFAULT_LABEL} nu a putut fi înregistrată (probabil o folosește alt program).")
                self.notify("alert", "alert", self._t("ntf.lbl_hotkey"), hotkey.DEFAULT_LABEL,
                            self._t("ntf.hotkey", k=hotkey.DEFAULT_LABEL))
        elif not want and self.hotkey is not None:
            self.hotkey.stop()
            self.hotkey = None

    def request_confirm(self) -> None:
        """Apelat din firul scurtăturii: arată popup-ul „Mergi în pauză? / Începe lucrul?”. NU pontează singur."""
        if self.popup_mode == "idle" or self.quitting:      # așteaptă răspunsul la inactivitate
            return
        self.popup_mode = "confirm"
        self.confirm_seq += 1                               # o închidere programată pentru o deschidere veche nu o atinge pe asta
        self.open_popup()                                   # openAs('confirm') pune cardul și cere datele înainte de afișare

    def finish_confirm_if(self, seq: int) -> None:
        """Închiderea automată după confirmare, doar dacă e aceeași fereastră (n-a fost redeschisă între timp)."""
        if self.popup_mode == "confirm" and self.confirm_seq == seq:
            self.finish_confirm()

    def punch_feedback(self, r: dict) -> None:
        """Notificare Windows după orice pontare reușită (buton din Azi, tray, Ctrl+Alt+Shift+P):
        „Pauză începută la 13:42 / Ai 0:28 de pauză rămasă” sau „Lucrezi din 14:10 / Mai ai 3:49 · pleci la 16:56”."""
        s = r.get("state") or {}
        hm, b = self._hm, (lambda x: f"<b>{x}</b>")
        t = datetime.now().strftime("%H:%M")
        if s.get("status") == REST:
            left = max(0, int(s.get("break_s", 0)) - int(s.get("rested_s", 0)))
            body = self._t("ntf.leftRest", l=hm(left)) if left > 0 else self._t("ntf.restNone")
            rich = self._t("ntf.leftRest", l=b(hm(left))) if left > 0 else html.escape(body)
            self.notify("rest", "cup", self._t("ntf.lbl_restStart"), t, rich, sub_html=True, plain=body)
        else:
            wl, est = int(s.get("work_left_s") or 0), s.get("est") or ""
            body = self._t("ntf.leftWork", l=hm(wl), e=est) if wl > 0 and est else self._t("ntf.workDone")
            rich = self._t("ntf.leftWork", l=b(hm(wl)), e=b(html.escape(est))) if wl > 0 and est else html.escape(body)
            self.notify("work", "bag", self._t("ntf.lbl_workStart"), t, rich, sub_html=True, plain=body)

    def finish_confirm(self) -> None:
        self.popup_mode = "pause"
        self.popup_visible = False
        self.popup_next = 0.0
        self._hide_popup()

    def _on_popup_closing(self):
        if self._allow_close():
            return True
        self.close_popup()
        return False

    def finish_idle(self) -> None:
        """Ascunde popup-ul de inactivitate și revine la modul „pauză"."""
        self.idle_event = None
        self.popup_mode = "pause"
        self.popup_visible = False
        self.popup_next = 0.0
        self._hide_popup()

    def _idle_logic(self, s: dict) -> None:
        # Detectarea inactivității a fost scoasă (8.12.2026): contează doar ultimul status (WORKING rămâne WORKING).
        self.idle_tracker = None
        return
        cfg = self.c.cfg
        thr = int(cfg["idle_min"]) * 60
        if self.idle_tracker is None or self.idle_tracker.threshold_s != thr:
            self.idle_tracker = IdleTracker(thr)
        ev = self.idle_tracker.update(datetime.now(), idle.idle_seconds(), s["status"])
        if ev and self.popup_mode != "idle":
            self.idle_event = ev
            self.popup_mode = "idle"
            self.open_popup()

    def _popup_logic(self, s: dict) -> None:
        if self.popup_mode in ("idle", "confirm"):        # așteaptă răspunsul; nu-l ascunde pauza
            return
        if not (s["rest_over"] and s["pause_popup"]):
            self.popup_next = 0.0
            if self.popup_visible:           # a pornit lucrul între timp
                self.close_popup()
                self.popup_next = 0.0
            return
        if not self.popup_visible and time.time() >= self.popup_next:
            self.open_popup()

    # ---- tray + notificări ----
    def refresh_tray(self) -> None:
        s = self.c.state()
        st = s["status"]
        # pystray: o imagine setată înainte ca iconul să fie vizibil doar se memorează, iar la apariție Windows primește
        # vechea imagine (bulina gri rămânea gri deși statusul era WORK). De aceea retrimitem culoarea: la 2 s în primele
        # 20 s de la pornire (doar când iconul e vizibil), apoi o dată la 5 min ca plasă de siguranță; altfel doar la schimbare.
        now = time.time()
        if COLORS[st] != self._icon_color or (now >= self._icon_next and self.icon.visible):
            self._icon_color = COLORS[st]
            self.icon.icon = make_icon(COLORS[st])
            self._icon_next = now + (2 if now - self._icon_started < 20 else 300)
        title = self._t("tray.title", label=s["label"], w=s["worked"][:5])
        if title != self._icon_title:            # titlul la minut, nu la secundă
            self._icon_title = title
            self.icon.title = title
        today = date.today()
        if s["rest_over"] and not s["pause_popup"] and (today, "pauza") not in self.notified:
            self.notified.add((today, "pauza"))
            self.notify("alert", "cup", self._t("ntf.lbl_over"), "+" + self._hm(s["rested_s"] - s["break_s"]),
                        self._t("ntf.over_sub", r=self._hm(s["rested_s"]), b=self._hm(s["break_s"])))
        if st == WORK and (today, "8h") not in self.notified:
            done = self.c.take_done_message(datetime.now())     # o dată pe zi; "" în zile libere / sub 8 h
            if done:
                self.notified.add((today, "8h"))
                self.notify("work", "check", self._t("ntf.lbl_done"), self._hm(s["worked_s"]), done)
        if st == WORK:
            warn = self.c.take_break_message(datetime.now())    # o dată pe zi, la 7 h lucrate fără pauza completă
            if warn:
                self.notify("rest", "cup", self._t("ntf.lbl_break"), self._hm(s["pause_left_s"]), warn)
        for msg in self.c.take_over_messages(datetime.now()):   # +1 h, +2 h… recuperat azi; „Ești la zi!”
            self.notify("work", "star", self._t("ntf.lbl_overtime"), sub=msg)
        for key in self.c.due_reminders(datetime.now()):
            if (today, key) not in self.notified:
                self.notified.add((today, key))
                self._reminder(key, s)

    def _reminder(self, key: str, s: dict) -> None:
        """Mementourile zilei, fiecare cu valoarea lui mare: ora acum / lucrat azi / pauza rămasă."""
        now = datetime.now()
        lbl = self._t("ntf.lbl_remind")
        if key == "break":
            self.notify("rest", "cup", self._t("ntf.lbl_break"), self._hm(s["pause_left_s"]), self.c.break_left_text(now))
        elif key == "late":
            self.notify("alert", "clock", lbl, now.strftime("%H:%M"), self._t("ntf.late"))
        elif key == "start":
            self.notify("info", "clock", lbl, now.strftime("%H:%M"), self._t("ntf.start"))
        elif key == "end":
            self.notify("work", "bag", lbl, self._hm(s["worked_s"]), self._t("ntf.end"))

    def _loop(self) -> None:
        while not self.quitting:
            try:
                self.refresh_tray()
                s = self.c.state()
                self._idle_logic(s)
                self._popup_logic(s)
            except Exception:
                log_error(traceback.format_exc())
            time.sleep(1)

    # ---- actualizări ----
    def apply_update(self) -> dict:
        """Pornește scriptul de înlocuire (așteaptă ieșirea acestui proces) și închide aplicația."""
        inst = updater.install_dir()
        if inst is None:
            return {"ok": False, "error": self._t("err.only_installed")}
        staged = updater.staged_version(inst)
        if not staged or not updater.is_newer(staged, VERSION):
            return {"ok": False, "error": self._t("err.no_staged")}
        ok, msg = updater.launch_apply(inst)
        if not ok:
            return {"ok": False, "error": msg if self.c.lang == "ro" else self._t("upd.failed")}
        with self.c.lock:                            # după repornire: notificare „Pontix s-a actualizat la …”
            self.c.cfg["updated_from"] = VERSION
            save_config(self.c.folder, self.c.cfg)
        threading.Timer(0.5, self.quit).start()      # răspunsul ajunge întâi în UI
        return {"ok": True}

    AUTO_IDLE_S = 600      # fereastra deschisă, dar fără mouse/tastatură 10 min → se poate instala

    def _maybe_auto_apply(self) -> None:
        """Actualizarea descărcată se instalează singură (fără nimic manual pe fiecare PC), doar când nu deranjează:
        fereastra Pontix ascunsă (în tray) sau 10 min fără mouse/tastatură, nicio fereastră mică deschisă.
        Aplicația repornește în câteva secunde în tray; datele nu se ating (Pontix-date e exclus din copiere)."""
        if self.quitting or not self.c.cfg.get("update_check", True):
            return
        if self.popup_visible or self.popup_mode != "pause":
            return
        if self.window_visible and idle.idle_seconds() < self.AUTO_IDLE_S:
            return
        inst = updater.install_dir()
        staged = updater.staged_version(inst) if inst else None
        if not staged or not updater.is_newer(staged, VERSION):
            return
        r = self.apply_update()
        if not r.get("ok"):
            log_error(f"Instalarea automată a actualizării {staged} a eșuat: {r.get('error')}")

    def _updated_notice(self) -> None:
        """Prima pornire după o actualizare: notificare scurtă cu versiunea nouă (o singură dată)."""
        with self.c.lock:
            old = self.c.cfg.pop("updated_from", None)
            if old is None:
                return
            save_config(self.c.folder, self.c.cfg)
        if old != VERSION:
            self.notify("info", "up", self._t("ntf.lbl_update"), "v" + VERSION, self._t("ntf.updated", v=VERSION))

    def _update_loop(self) -> None:
        """Fir de fundal: prima verificare după ~60 s; apoi la 5 min se uită dacă a trecut o oră de la ultima verificare
        (UpdateService.should_check); rețeaua nu atinge _loop / UI. Versiunea descărcată se instalează singură
        când aplicația nu e folosită (_maybe_auto_apply)."""
        time.sleep(5)                                # iconița din tray trebuie să fie pornită pentru notificare
        self._updated_notice()
        delay = 55
        while not self.quitting:
            for _ in range(delay):
                if self.quitting:
                    return
                time.sleep(1)
            delay = 300
            try:
                now = datetime.now()
                if self.updates.should_check(now):
                    self.updates.check_and_stage(now)
                self._maybe_auto_apply()
                if self.quitting:
                    return
                note = self.updates.take_update_notice(datetime.now())
                if note:
                    self.notify("info", "up", self._t("ntf.lbl_update"), sub=note)
            except Exception:
                log_error(traceback.format_exc())

    def run(self) -> None:
        self.icon.run_detached()
        self.apply_hotkey()
        threading.Thread(target=self._loop, daemon=True).start()
        threading.Thread(target=self._update_loop, daemon=True).start()
        self._fg_before = toast.foreground()
        webview.start()
        self.quitting = True
        if self.hotkey is not None:
            self.hotkey.stop()
        self.icon.stop()


def crash_dialog(text: str) -> None:
    log_error(text)
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(
            0, i18n.tr("box.crash_saved", config_lang(), path=FOLDER / "error.log") + f"\n\n{text[-1500:]}",
            i18n.tr("box.crash_title", config_lang()), 0x10)
    except Exception:
        pass


if __name__ == "__main__":
    try:
        try:
            if not os.environ.get("PONTAJ_DATA") and getattr(sys, "frozen", False):
                # Pontaj-date -> Pontix-date (redenumit; copiat dacă e blocat; dacă există ambele, se folosește cel nou)
                datadir.migrate_legacy_dir(FOLDER, FOLDER.parent / datadir.LEGACY_DATA_DIR_NAME)
            datadir.ensure_writable(FOLDER)
        except datadir.DataDirError as e:      # ex. exe în Program Files: mesaj clar și oprire
            try:
                import ctypes
                ctypes.windll.user32.MessageBoxW(0, str(e), "Pontix", 0x10)
            except Exception:
                pass
            sys.exit(1)
        if not os.environ.get("PONTAJ_DATA"):
            # prima pornire: copiază datele vechi din AppData (pontix, apoi pontaj); nu suprascrie date existente
            for old in (APPDATA_FOLDER, datadir.legacy_appdata_folder(os.environ.get("APPDATA"))):
                datadir.migrate_from(old, FOLDER)
        if not single.acquire("Local\\Pontix-" + hashlib.sha1(str(FOLDER).lower().encode()).hexdigest()[:12]):
            if not START_HIDDEN:             # pornit manual cât timp rulează deja
                single.message(i18n.tr("box.running", config_lang()))
            sys.exit(0)
        try:                                 # actualizare descărcată ieri → se instalează acum, înainte de UI
            _inst = updater.install_dir()
            _sv = updater.staged_version(_inst) if _inst else None
            if _sv and updater.is_newer(_sv, VERSION):
                if updater.launch_apply(_inst)[0]:
                    os._exit(0)          # mutex-ul se eliberează la ieșirea procesului; scriptul așteaptă PID-ul
            elif _sv:
                updater.discard_staged(_inst)
        except Exception:
            log_error(traceback.format_exc())
        Ui().run()
    except Exception:
        crash_dialog(traceback.format_exc())
