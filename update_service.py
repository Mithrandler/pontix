"""Actualizare: verificare + descărcare în fundal o dată pe oră (decis 16.12), notificare o dată pe zi pentru aceeași versiune. Fără UI, fără rețea în teste
(ceasul, sesiunea HTTP și folderul de instalare sunt injectabile)."""
from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable

import updater
from core import save_config
from i18n import tr
from version import VERSION

CHECK_EVERY = timedelta(hours=1)


class UpdateService:
    def __init__(self, controller, session=None, install_dir: Callable[[], Path | None] | None = None,
                 version: str = VERSION) -> None:
        self.c = controller
        self.session = session
        self._install_dir = install_dir or (lambda: updater.install_dir())
        self.version = version
        self.last: dict | None = None            # ultimul rezultat al verificării (din această rulare)

    # ---- helpers ----
    def inst(self) -> Path | None:
        return self._install_dir()

    def _staged(self) -> str | None:
        inst = self.inst()
        v = updater.staged_version(inst) if inst else None
        return v if v and updater.is_newer(v, self.version) else None

    def _t(self, key: str, **kw) -> str:
        return tr(key, self.c.lang, **kw)

    def _status(self, state: str, message: str, latest: str | None = None) -> dict:
        return {"current": self.version, "latest": latest, "staged": self._staged(), "state": state,
                "message": message}

    # ---- API ----
    def should_check(self, now: datetime) -> bool:
        with self.c.lock:
            cfg = self.c.cfg
            if not cfg.get("update_check", True):
                return False
            try:                                   # format vechi (doar data) sau lipsă -> se verifică
                last = datetime.fromisoformat(str(cfg.get("update_last_check") or ""))
            except ValueError:
                return True
            return not (timedelta() <= now - last < CHECK_EVERY)

    def check_and_stage(self, now: datetime) -> dict:
        """Rețea (fără lock). Notează data verificării, descarcă dacă există o versiune mai nouă."""
        info = updater.latest_release(self.session)
        with self.c.lock:
            self.c.cfg["update_last_check"] = now.isoformat(timespec="seconds")
            save_config(self.c.folder, self.c.cfg)
        if info is None:
            r = self._status("eroare", self._t("upd.check_failed"))
        else:
            latest = info["version"]
            if not updater.is_newer(latest, self.version):
                r = self._status("la_zi", self._t("upd.latest"), latest)
            else:
                inst = self.inst()
                if inst is None:
                    r = self._status("doar_sursa", self._t("upd.only_installed", v=latest), latest)
                else:
                    ok, msg = updater.download_and_stage(info, inst, self.session)
                    r = (self._status("pregatit", self._t("upd.ready", v=latest), latest) if ok
                         else self._status("eroare", self._fail_text(msg), latest))
        self.last = r
        return r

    def _fail_text(self, msg: str) -> str:
        """Mesajul de eroare al updater-ului (în română, „Actualizarea a eșuat: {detaliu}”) în limba aleasă."""
        if self.c.lang == "ro":
            return msg or tr("upd.failed", "ro")
        detail = (msg or "").partition(": ")[2]
        return tr("upd.failed_detail", self.c.lang, e=detail) if detail else tr("upd.failed", self.c.lang)

    def status(self) -> dict:
        """Starea curentă fără rețea."""
        staged = self._staged()
        if staged:
            r = self._status("pregatit", self._t("upd.ready", v=staged), staged)
        elif self.last and self.last["state"] != "pregatit":
            r = dict(self.last, staged=None)
        else:
            r = self._status("la_zi", "")
        if self.inst() is None and r["state"] == "la_zi":
            r["state"], r["message"] = "doar_sursa", self._t("err.only_installed")
        with self.c.lock:
            r["update_check"] = bool(self.c.cfg.get("update_check", True))
        if not r["update_check"] and r["state"] == "la_zi":
            r["state"] = "oprit"
        return r

    def take_update_notice(self, now: datetime) -> str:
        staged = self._staged()
        if not staged:
            return ""
        with self.c.lock:
            key = f"{now.date().isoformat()}|{staged}"    # o dată pe zi pentru aceeași versiune; o versiune nouă se anunță iar
            if self.c.cfg.get("update_notified") == key:
                return ""
            self.c.cfg["update_notified"] = key
            save_config(self.c.folder, self.c.cfg)
        return self._t("upd.notice", v=staged)
