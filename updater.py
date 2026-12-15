"""Actualizare din GitHub Releases (fără UI). Funcțiile publice nu aruncă excepții."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path, PurePosixPath, PureWindowsPath

from version import APP, ASSET, REPO

UA = "Pontix-updater"
# scriptul de înlocuire: consolă ascunsă, grup de procese propriu (supraviețuiește ieșirii aplicației)
CREATE_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)


def parse_version(s: str) -> tuple[int, int, int]:
    """'v1.2.3' / '1.2.3' -> (1, 2, 3). Ridică ValueError dacă nu e valid."""
    m = re.fullmatch(r"\s*[vV]?(\d+)\.(\d+)\.(\d+)\s*", str(s))
    if not m:
        raise ValueError(f"versiune invalidă: {s!r}")
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def is_newer(remote: str, local: str) -> bool:
    try:
        return parse_version(remote) > parse_version(local)
    except (ValueError, TypeError):
        return False


def latest_release(session=None, timeout: int = 15) -> dict | None:
    try:
        try:
            from controller import use_os_certificates
            use_os_certificates()
        except Exception:
            pass
        if session is None:
            import requests
            session = requests
        r = session.get(f"https://api.github.com/repos/{REPO}/releases/latest",
                        headers={"Accept": "application/vnd.github+json", "User-Agent": UA},
                        timeout=timeout)
        if r.status_code != 200:
            return None
        d = r.json()
        if d.get("draft") or d.get("prerelease"):
            return None
        tag = str(d.get("tag_name") or "")
        ver = ".".join(str(x) for x in parse_version(tag))
        urls = {a.get("name"): a.get("browser_download_url") for a in d.get("assets") or []}
        zip_url, sha_url = urls.get(ASSET), urls.get(ASSET + ".sha256")
        if not zip_url or not sha_url:
            return None
        return {"version": ver, "tag": tag, "zip_url": zip_url, "sha256_url": sha_url,
                "notes": str(d.get("body") or "")[:500]}
    except Exception:
        return None


def install_dir() -> Path | None:
    return Path(sys.executable).parent if getattr(sys, "frozen", False) else None


def _ready(inst: Path) -> Path:
    return inst / "_update" / "ready.json"


def staged_version(inst: Path) -> str | None:
    try:
        v = json.loads(_ready(inst).read_text(encoding="utf-8"))["version"]
        if (inst / "_update" / "new" / APP / f"{APP}.exe").is_file():
            return str(v)
    except Exception:
        pass
    return None


def discard_staged(inst: Path) -> None:
    shutil.rmtree(inst / "_update", ignore_errors=True)


def _safe_member(name: str) -> bool:
    n = name.replace("\\", "/")
    if n.startswith("/") or PureWindowsPath(name).drive or PureWindowsPath(name).is_absolute():
        return False
    return ".." not in PurePosixPath(n).parts


def download_and_stage(info: dict, inst: Path, session=None) -> tuple[bool, str]:
    try:
        have = staged_version(inst)
        if have and not is_newer(info["version"], have):
            return True, "deja pregătit"
        try:
            from controller import use_os_certificates
            use_os_certificates()
        except Exception:
            pass
        if session is None:
            import requests
            session = requests
        hdr = {"User-Agent": UA}
        work = inst / "_update"
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True)

        r = session.get(info["sha256_url"], headers=hdr, timeout=30)
        r.raise_for_status()
        toks = r.text.split()
        if not toks:
            raise ValueError("sha256 gol")
        want = toks[0].strip().lower()

        zpath = work / ASSET
        h = hashlib.sha256()
        r = session.get(info["zip_url"], headers=hdr, stream=True, timeout=60)
        r.raise_for_status()
        with open(zpath, "wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 16):
                if chunk:
                    h.update(chunk)
                    f.write(chunk)
        if h.hexdigest().lower() != want:
            raise ValueError("suma de control nu se potrivește")

        new = work / "new"
        with zipfile.ZipFile(zpath) as z:
            for n in z.namelist():
                if not _safe_member(n):
                    raise ValueError("arhivă nesigură")
            z.extractall(new)
        zpath.unlink()
        if not (new / APP / f"{APP}.exe").is_file():
            raise ValueError(f"arhiva nu conține {APP}\\{APP}.exe")
        _ready(inst).write_text(json.dumps({"version": info["version"]}), encoding="utf-8")
        return True, ""
    except Exception as e:
        shutil.rmtree(inst / "_update", ignore_errors=True)
        return False, f"Actualizarea a eșuat: {e}"


def build_apply_script(inst: Path, pid: int, exe_name: str = f"{APP}.exe") -> str:
    i = str(inst).rstrip("\\")
    # după NUME (nu cale): robocopy /MIR nu șterge niciodată în destinație folderele cu aceste nume (datele utilizatorului)
    xd = f'"{APP}-date" "Pontaj-date" "_update"'
    opts = "/R:3 /W:2 /NFL /NDL /NJH /NJS"
    return "\r\n".join([
        "@echo off",
        "setlocal",
        f"set PID={int(pid)}",
        'set LOG="%TEMP%\\pontix-update.log"',
        "set /a N=0",
        ":wait",
        'tasklist /FI "PID eq %PID%" 2>nul | find "%PID%" >nul',
        "if errorlevel 1 goto go",
        "set /a N+=1",
        "if %N% GEQ 60 goto go",
        "ping -n 2 127.0.0.1 >nul",          # ~1 s; `timeout` nu merge fără consolă (proces detașat)
        "goto wait",
        ":go",
        "echo [%date% %time%] start >> %LOG%",
        f'robocopy "{i}" "{i}\\_update\\prev" /MIR /XD {xd} {opts} >> %LOG%',
        f'robocopy "{i}\\_update\\new\\{APP}" "{i}" /MIR /XD {xd} {opts} >> %LOG%',
        "if errorlevel 8 (",
        "  echo [%date% %time%] eroare, restaurare >> %LOG%",
        f'  robocopy "{i}\\_update\\prev" "{i}" /MIR /XD {xd} {opts} >> %LOG%',
        ")",
        f'start "" "{i}\\{exe_name}" --tray',
        f'rd /s /q "{i}\\_update"',
        'del "%~f0" & exit /b',
        "",
    ])


def launch_apply(inst: Path, pid: int | None = None) -> tuple[bool, str]:
    try:
        if not getattr(sys, "frozen", False):
            return False, "doar în aplicația instalată"
        if not staged_version(inst):
            return False, "nu există o actualizare pregătită"
        path = Path(os.environ.get("TEMP") or ".") / "pontix-update.cmd"
        path.write_text(build_apply_script(inst, pid if pid is not None else os.getpid()),
                        encoding="utf-8")
        subprocess.Popen(["cmd", "/c", str(path)],
                         # fără DETACHED_PROCESS: fără consolă, tasklist/find/ping din script nu rulează
                         creationflags=CREATE_FLAGS,
                         close_fds=True)
        return True, ""
    except Exception as e:
        return False, f"Nu am putut porni actualizarea: {e}"
