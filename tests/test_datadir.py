import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import datadir
from datadir import DataDirError, ensure_writable, migrate_from, migrate_legacy_dir, resolve


def test_resolve_priorities(tmp_path):
    exe = tmp_path / "app" / "Pontix.exe"
    appdata = tmp_path / "AppData" / "pontix"
    assert resolve("X:/alt", True, exe, appdata) == Path("X:/alt")             # PONTAJ_DATA câștigă
    assert resolve(None, True, exe, appdata) == exe.parent.resolve() / "Pontix-date"
    assert resolve(None, False, exe, appdata) == appdata                        # din surse: AppData


def test_ensure_writable_creates_and_cleans(tmp_path):
    f = tmp_path / "x" / "Pontix-date"
    ensure_writable(f)
    assert f.is_dir() and not list(f.iterdir())


def test_ensure_writable_error_message(tmp_path):
    blocker = tmp_path / "fisier"
    blocker.write_text("x")
    with pytest.raises(DataDirError) as e:
        ensure_writable(blocker / "Pontix-date")      # părintele e fișier: nu se poate crea
    assert "Nu pot scrie" in str(e.value)


def test_migrate_copies_once_and_keeps_originals(tmp_path):
    old, new = tmp_path / "old", tmp_path / "new"
    (old / "backup").mkdir(parents=True)
    (old / "events.csv").write_text("2026-11-25T08:00:00,WORK\n")
    (old / "config.json").write_text("{}")
    (old / "backup" / "b.csv").write_text("b")
    new.mkdir()
    assert migrate_from(old, new)
    assert (new / "events.csv").read_text().startswith("2026-11-25") and (new / "backup" / "b.csv").exists()
    assert (old / "events.csv").exists()                                        # originalul rămâne
    (new / "events.csv").write_text("nou")
    assert not migrate_from(old, new)                                           # nu suprascrie date noi
    assert (new / "events.csv").read_text() == "nou"


def test_rotate_backup_6_daily_then_weekly_keep_4(tmp_path):
    from datetime import date, timedelta
    (tmp_path / "events.csv").write_text("x")
    (tmp_path / "config.json").write_text("secret")
    start = date(2026, 11, 1)
    kinds = [datadir.rotate_backup(tmp_path, start + timedelta(days=i)) for i in range(7)]
    assert kinds == ["zilnic"] * 6 + ["saptamanal"]
    assert not list((tmp_path / "backup" / "zilnic").iterdir())             # zilnicele s-au șters
    assert [p.name for p in (tmp_path / "backup" / "saptamanal").iterdir()] == ["2026-11-07"]
    assert datadir.rotate_backup(tmp_path, start + timedelta(days=6)) == ""  # deja făcut azi
    assert not any((tmp_path / "backup").rglob("config.json"))               # tokenul nu se copiază
    for i in range(7, 7 * 6):                                                # încă 5 săptămâni
        datadir.rotate_backup(tmp_path, start + timedelta(days=i))
    weekly = sorted(p.name for p in (tmp_path / "backup" / "saptamanal").iterdir())
    assert len(weekly) == 4 and weekly[-1] == "2026-12-12"                   # doar ultimele 4
    assert len(list((tmp_path / "backup" / "zilnic").iterdir())) <= 6


def test_rotate_backup_moves_legacy_dated_folders(tmp_path):
    from datetime import date
    (tmp_path / "backup" / "2026-11-20").mkdir(parents=True)
    datadir.rotate_backup(tmp_path, date(2026, 11, 26))
    assert (tmp_path / "backup" / "zilnic" / "2026-11-20").is_dir()
    assert not (tmp_path / "backup" / "2026-11-20").exists()


def test_migrate_nothing_to_copy(tmp_path):
    new = tmp_path / "new"
    new.mkdir()
    assert not migrate_from(tmp_path / "lipsa", new)
    assert not migrate_from(new, new)


def _mk_old(root):
    old = root / "Pontaj-date"
    (old / "backup").mkdir(parents=True)
    (old / "events.csv").write_text("2026-11-25T08:00:00,WORK\n")
    (old / "backup" / "b.csv").write_text("b")
    return old


def test_legacy_only_old_is_renamed(tmp_path):
    old = _mk_old(tmp_path)
    new = tmp_path / "Pontix-date"
    assert migrate_legacy_dir(new, old) == "renamed"
    assert not old.exists()
    assert (new / "events.csv").read_text().startswith("2026-11-25") and (new / "backup" / "b.csv").exists()


def test_legacy_both_exist_new_used_old_untouched(tmp_path):
    old = _mk_old(tmp_path)
    new = tmp_path / "Pontix-date"
    new.mkdir()
    (new / "events.csv").write_text("nou")
    assert migrate_legacy_dir(new, old) == ""
    assert (new / "events.csv").read_text() == "nou"
    assert (old / "events.csv").read_text().startswith("2026-11-25")


def test_legacy_neither_creates_new(tmp_path):
    new = tmp_path / "Pontix-date"
    assert migrate_legacy_dir(new, tmp_path / "Pontaj-date") == ""
    ensure_writable(new)
    assert new.is_dir() and not (tmp_path / "Pontaj-date").exists()


def test_legacy_rename_locked_falls_back_to_copy(tmp_path, monkeypatch):
    old = _mk_old(tmp_path)
    new = tmp_path / "Pontix-date"

    def locked(*a, **k):
        raise PermissionError("blocat")
    monkeypatch.setattr(datadir.os, "replace", locked)
    assert migrate_legacy_dir(new, old) == "copied"
    assert (new / "events.csv").exists() and (old / "events.csv").exists()   # originalul rămâne


def test_appdata_names(tmp_path):
    assert datadir.appdata_folder(str(tmp_path)) == tmp_path / "pontix"
    assert datadir.legacy_appdata_folder(str(tmp_path)) == tmp_path / "pontaj"