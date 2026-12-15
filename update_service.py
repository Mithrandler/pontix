"""Actualizare zilnică: verificare + descărcare în fundal, notificare o dată pe zi. Fără UI, fără rețea în teste
(ceasul, sesiunea HTTP și folderul de instalare sunt injectabile)."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Callable

import updater
from core import save_config
from version import VERSION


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

    def _status(self, state: str, message: str, latest: str | None = None) -> dict:
        return {"current": self.version, "latest": latest, "staged": self._staged(), "state": state,
                "message": message}

    # ---- API ----
    def should_check(self, now: datetime) -> bool:
        with self.c.lock:
            cfg = self.c.cfg
            return bool(cfg.get("update_check", True)) and cfg.get("update_last_check") != now.date().isoformat()

    def check_and_stage(self, now: datetime) -> dict:
        """Rețea (fără lock). Notează data verificării, descarcă dacă există o versiune mai nouă."""
        info = updater.latest_release(self.session)
        with self.c.lock:
            self.c.cfg["update_last_check"] = now.date().isoformat()
            save_config(self.c.folder, self.c.cfg)
        if info is None:
            r = self._status("eroare", "Nu am putut verifica actualizările.")
        else:
            latest = info["version"]
            if not updater.is_newer(latest, self.version):
                r = self._status("la_zi", "Ai ultima versiune.", latest)
            else:
                inst = self.inst()
                if inst is None:
                    r = self._status("doar_sursa", f"Versiunea {latest} e disponibilă, dar actualizarea merge doar în "
                                                   "aplicația instalată.", latest)
                else:
                    ok, msg = updater.download_and_stage(info, inst, self.session)
                    r = (self._status("pregatit", f"Versiunea {latest} e gata.", latest) if ok
                         else self._status("eroare", msg or "Actualizarea a eșuat.", latest))
        self.last = r
        return r

    def status(self) -> dict:
        """Starea curentă fără rețea."""
        staged = self._staged()
        if staged:
            r = self._status("pregatit", f"Versiunea {staged} e gata.", staged)
        elif self.last and self.last["state"] != "pregatit":
            r = dict(self.last, staged=None)
        else:
            r = self._status("la_zi", "")
        if self.inst() is None and r["state"] == "la_zi":
            r["state"], r["message"] = "doar_sursa", "Disponibil doar în aplicația instalată."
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
            day = now.date().isoformat()
            if self.c.cfg.get("update_notified") == day:
                return ""
            self.c.cfg["update_notified"] = day
            save_config(self.c.folder, self.c.cfg)
        return f"Versiunea {staged} e gata. Se instalează la următoarea pornire (sau Setări › Actualizează acum)."
