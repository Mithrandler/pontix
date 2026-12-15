"""Unde ține aplicația datele: folderul „Pontix-date” lângă Pontix.exe
(vechiul „Pontaj-date” se mută/copiază singur la prima pornire).

Fără UI, fără rețea, ca să poată fi testat.
"""
from __future__ import annotations

import os
import re
import shutil
from datetime import date
from pathlib import Path

DATA_DIR_NAME = "Pontix-date"
LEGACY_DATA_DIR_NAME = "Pontaj-date"      # numele dinainte de redenumirea în Pontix
LEGACY_APPDATA_NAME = "pontaj"
_FILES = ("config.json", "events.csv", "days_off.csv", "notes.csv", "prior.csv", "last_response.txt")


class DataDirError(RuntimeError):
    pass


def appdata_folder(appdata: str | Path | None, home: Path | None = None) -> Path:
    return Path(appdata or (home or Path.home())) / "pontix"


def legacy_appdata_folder(appdata: str | Path | None, home: Path | None = None) -> Path:
    return Path(appdata or (home or Path.home())) / LEGACY_APPDATA_NAME


def resolve(env_override: str | None, frozen: bool, exe: Path | None, appdata: Path) -> Path:
    """PONTAJ_DATA (teste) > Pontix-date lângă exe (versiunea .exe) > AppData (rulare din surse)."""
    if env_override:
        return Path(env_override)
    if frozen and exe is not None:
        return Path(exe).resolve().parent / DATA_DIR_NAME
    return appdata


def ensure_writable(folder: Path) -> None:
    """Creează folderul și verifică dreptul de scriere; altfel DataDirError cu mesaj clar."""
    try:
        folder.mkdir(parents=True, exist_ok=True)
        probe = folder / ".scriere.tmp"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
    except OSError as e:
        raise DataDirError(
            f"Nu pot scrie în folderul de date:\n{folder}\n\n"
            "Mută Pontix.exe într-un folder în care ai drept de scriere "
            f"(de ex. Documents\\Pontix sau C:\\Pontix), nu în Program Files.\n({type(e).__name__})") from e


def migrate_legacy_dir(new: Path, old: Path) -> str:
    """Redenumirea Pontaj-date -> Pontix-date, fără pierdere de date.
    - `new` există deja (cu sau fără `old`): nu se face nimic, `old` rămâne neatins -> "".
    - doar `old` există: se redenumește în `new` (os.replace) -> "renamed"; dacă redenumirea eșuează
      (folder blocat), se copiază arborele și `old` rămâne pe loc -> "copied".
    - niciunul: nu se face nimic (folderul nou îl creează `ensure_writable`) -> ""."""
    if new.exists() or not old.is_dir():
        return ""
    try:
        os.replace(old, new)
        return "renamed"
    except OSError:
        pass
    try:
        shutil.copytree(old, new)
    except OSError as e:
        shutil.rmtree(new, ignore_errors=True)
        raise DataDirError(
            f"Nu pot muta datele vechi din:\n{old}\n\nîn:\n{new}\n\n"
            f"Închide alte programe care folosesc folderul și pornește din nou.\n({type(e).__name__})") from e
    return "copied"


_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
BACKUP_FILES = ("events.csv", "days_off.csv", "notes.csv", "prior.csv")


def rotate_backup(folder: Path, today: date, daily_keep: int = 6, weekly_keep: int = 4) -> str:
    """Un backup pe zi, rotit: 6 zilnice, a 7-a copie devine săptămânală și zilnicele se șterg;
    se păstrează doar ultimele `weekly_keep` săptămânale. Întoarce 'zilnic', 'saptamanal' sau '' (deja făcut azi).
    Structura: backup/zilnic/AAAA-LL-ZZ și backup/saptamanal/AAAA-LL-ZZ (fără config.json, care are tokenul)."""
    root = folder / "backup"
    daily_dir, weekly_dir = root / "zilnic", root / "saptamanal"
    daily_dir.mkdir(parents=True, exist_ok=True)
    weekly_dir.mkdir(parents=True, exist_ok=True)
    for old in root.iterdir():                 # backup-uri zilnice făcute de versiunea anterioară
        if old.is_dir() and _DATE.fullmatch(old.name) and not (daily_dir / old.name).exists():
            shutil.move(str(old), str(daily_dir / old.name))

    def days(d: Path) -> list[Path]:
        return sorted(p for p in d.iterdir() if p.is_dir() and _DATE.fullmatch(p.name))

    name = today.isoformat()
    if (daily_dir / name).exists() or (weekly_dir / name).exists():
        return ""
    weekly = len(days(daily_dir)) >= daily_keep
    dest = (weekly_dir if weekly else daily_dir) / name
    dest.mkdir()
    for f in BACKUP_FILES:
        if (folder / f).exists():
            shutil.copy2(folder / f, dest / f)
    if weekly:
        for d in days(daily_dir):
            shutil.rmtree(d, ignore_errors=True)
        for d in days(weekly_dir)[:-weekly_keep]:
            shutil.rmtree(d, ignore_errors=True)
    return "saptamanal" if weekly else "zilnic"


def migrate_from(old: Path, new: Path) -> bool:
    """Copiază datele vechi (AppData) în folderul nou, doar dacă cel nou nu are încă date.
    Originalele rămân neatinse. True dacă s-a copiat ceva."""
    if old.resolve() == new.resolve() or not old.is_dir():
        return False
    if any((new / n).exists() for n in ("config.json", "events.csv")):
        return False
    copied = False
    for name in _FILES:
        if (old / name).is_file():
            shutil.copy2(old / name, new / name)
            copied = True
    if (old / "backup").is_dir() and not (new / "backup").exists():
        shutil.copytree(old / "backup", new / "backup")
    return copied
