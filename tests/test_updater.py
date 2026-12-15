"""Updater: fără rețea (sesiune falsă), zip-uri reale mici în tmp_path."""
import hashlib
import io
import zipfile
from pathlib import Path

import updater


class Resp:
    def __init__(self, status=200, data=None, text="", content=b""):
        self.status_code, self._data, self.text, self._content = status, data, text, content

    def json(self):
        return self._data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def iter_content(self, chunk_size=1):
        for i in range(0, len(self._content), 7):
            yield self._content[i:i + 7]


class Sess:
    def __init__(self, routes=None, exc=None):
        self.routes, self.exc = routes or {}, exc

    def get(self, url, **kw):
        if self.exc:
            raise self.exc
        return self.routes[url]


def make_zip(members):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for n, d in members.items():
            z.writestr(n, d)
    return buf.getvalue()


def release(assets=True, **kw):
    d = {"tag_name": "v1.2.3", "body": "x" * 600, "draft": False, "prerelease": False,
         "assets": [
             {"name": "Pontix.zip", "browser_download_url": "http://z"},
             {"name": "Pontix.zip.sha256", "browser_download_url": "http://s"},
         ] if assets else [{"name": "Pontix.zip", "browser_download_url": "http://z"}]}
    d.update(kw)
    return d


def test_parse_and_newer():
    assert updater.parse_version("v1.2.3") == (1, 2, 3)
    assert updater.parse_version("1.2.3") == (1, 2, 3)
    assert updater.is_newer("v1.0.10", "1.0.9")
    assert not updater.is_newer("1.0.0", "1.0.0")
    assert not updater.is_newer("garbage", "1.0.0")
    assert not updater.is_newer("1.0.1", "garbage")


def test_latest_release_ok():
    s = Sess({"https://api.github.com/repos/Mithrandler/pontix/releases/latest": Resp(data=release())})
    info = updater.latest_release(s)
    assert info["version"] == "1.2.3" and info["tag"] == "v1.2.3"
    assert info["zip_url"] == "http://z" and info["sha256_url"] == "http://s"
    assert len(info["notes"]) == 500


def test_latest_release_failures():
    url = "https://api.github.com/repos/Mithrandler/pontix/releases/latest"
    assert updater.latest_release(Sess({url: Resp(data=release(assets=False))})) is None
    assert updater.latest_release(Sess({url: Resp(status=404, data={})})) is None
    assert updater.latest_release(Sess(exc=OSError("net"))) is None
    assert updater.latest_release(Sess({url: Resp(data=release(prerelease=True))})) is None
    assert updater.latest_release(Sess({url: Resp(data=release(draft=True))})) is None


def stage(tmp_path, members, sha=None, version="1.2.3"):
    data = make_zip(members)
    digest = sha or hashlib.sha256(data).hexdigest().upper()
    s = Sess({"http://z": Resp(content=data), "http://s": Resp(text=digest + "  Pontix.zip\n")})
    info = {"version": version, "zip_url": "http://z", "sha256_url": "http://s"}
    return updater.download_and_stage(info, tmp_path, s), info, s


GOOD = {"Pontix/Pontix.exe": b"MZ", "Pontix/lib/a.dll": b"x"}


def test_stage_success(tmp_path):
    (ok, msg), info, s = stage(tmp_path, GOOD)
    assert ok, msg
    assert updater.staged_version(tmp_path) == "1.2.3"
    assert not (tmp_path / "_update" / "Pontix.zip").exists()
    assert updater.download_and_stage(info, tmp_path, s) == (True, "deja pregătit")
    updater.discard_staged(tmp_path)
    assert updater.staged_version(tmp_path) is None
    assert not (tmp_path / "_update").exists()


def test_stage_wrong_sha(tmp_path):
    (ok, msg), _, _ = stage(tmp_path, GOOD, sha="0" * 64)
    assert not ok and msg
    assert not (tmp_path / "_update").exists()


def test_stage_missing_exe(tmp_path):
    (ok, _), _, _ = stage(tmp_path, {"Pontix/readme.txt": b"x"})
    assert not ok and not (tmp_path / "_update").exists()


def test_stage_zip_slip(tmp_path):
    for bad in ("../evil.txt", "Pontix/../../evil.txt", "/abs.txt", "C:/abs.txt"):
        (ok, _), _, _ = stage(tmp_path, {**GOOD, bad: b"x"})
        assert not ok and not (tmp_path / "_update").exists()
    assert not (tmp_path.parent / "evil.txt").exists()


def test_apply_script():
    inst = Path(r"C:\Program Files\My App\Pontix")
    t = updater.build_apply_script(inst, 4321)
    assert "4321" in t and "tasklist" in t and "ping -n 2 127.0.0.1" in t and "timeout /t" not in t
    assert "/MIR" in t
    # excluderi după nume: protejează datele din destinație la /MIR
    for line in (l for l in t.splitlines() if "/MIR" in l):
        assert '/XD "Pontix-date" "Pontaj-date" "_update"' in line
    assert f'robocopy "{inst}\\_update\\new\\Pontix" "{inst}" /MIR /XD' in t
    assert "if errorlevel 8" in t
    assert f'robocopy "{inst}\\_update\\prev" "{inst}" /MIR' in t
    assert f'start "" "{inst}\\Pontix.exe" --tray' in t
    assert "pontix-update.log" in t and "rd /s /q" in t


def test_launch_not_frozen(tmp_path):
    assert updater.launch_apply(tmp_path) == (False, "doar în aplicația instalată")
