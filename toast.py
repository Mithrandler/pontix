"""Notificarea Pontix (decis 17.12.2026): un card mic în colțul din dreapta-jos, în tema aplicației (web/toast.html).

Fereastra pywebview e creată o singură dată, ascunsă; aici doar se arată / ascunde cu apeluri Win32 directe,
ca să NU ia focusul (pywebview.show() cheamă Activate(), care ar fura tastatura din programul în care scrii).
Coordonatele sunt în pixeli fizici (zona de lucru = ecranul fără taskbar, SPI_GETWORKAREA).
"""
from __future__ import annotations

import html
import json

try:
    import ctypes
    from ctypes import wintypes
    # instanță PROPRIE (nu ctypes.windll.user32, folosit și de pywebview / pystray): tipurile de mai jos nu le ating.
    # Fără argtypes, HWND_TOPMOST (-1) ajungea pe 64 de biți ca handle invalid (eroarea 1400).
    _u32 = ctypes.WinDLL("user32", use_last_error=True)
    _H = wintypes.HWND
    _u32.SetWindowPos.argtypes = [_H, _H, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint]
    _u32.SetWindowPos.restype = wintypes.BOOL
    _u32.GetWindowLongPtrW.argtypes = [_H, ctypes.c_int]
    _u32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    _u32.SetWindowLongPtrW.argtypes = [_H, ctypes.c_int, ctypes.c_ssize_t]
    _u32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
    _u32.GetWindowRect.argtypes = [_H, ctypes.POINTER(wintypes.RECT)]
    _u32.ShowWindow.argtypes = [_H, ctypes.c_int]
    _u32.GetDpiForWindow.argtypes = [_H]
    _u32.GetDpiForWindow.restype = ctypes.c_uint
    _u32.GetForegroundWindow.restype = _H
    _u32.SetForegroundWindow.argtypes = [_H]
    _u32.IsWindow.argtypes = [_H]
    _u32.IsWindowVisible.argtypes = [_H]
except Exception:                      # alt sistem (teste)
    _u32 = None

SIZE = (380, 108)                      # dimensiunea logică (px CSS); pe ecran se înmulțește cu scalarea Windows
MARGIN = 14                            # distanța de marginea zonei de lucru (logic)
SHOW_MS = 6500
_GWL_EXSTYLE = -20
_WS_EX_TOOLWINDOW = 0x80               # fără buton în taskbar / Alt+Tab
_WS_EX_NOACTIVATE = 0x08000000
_WS_EX_APPWINDOW = 0x40000
_HWND_TOPMOST = -1
_SWP_NOSIZE, _SWP_NOACTIVATE, _SWP_SHOWWINDOW = 0x1, 0x10, 0x40
_SW_HIDE = 0


def payload(kind: str, icon: str, label: str, big: str = "", sub: str = "", sub_html: bool = False,
            ms: int = SHOW_MS) -> dict:
    """Datele cardului. sub e text simplu (se escapează), sau HTML deja escapat (sub_html=True, ex. „Ai <b>0:28</b>…”)."""
    return {"kind": kind if kind in ("work", "rest", "alert", "info") else "info", "icon": icon,
            "label": label, "big": big, "sub": sub if sub_html else html.escape(sub), "ms": int(ms)}


def js_call(data: dict) -> str:
    """Apelul JS pentru pagina toast.html (JSON e și JavaScript valid; </ nu poate închide nimic, nu e în <script>)."""
    return "show(" + json.dumps(data, ensure_ascii=False) + ")"


def hwnd_of(window) -> int:
    try:
        return int(window.native.Handle.ToInt64())
    except Exception:
        return 0


def prepare(hwnd: int) -> None:
    """O singură dată: fără taskbar, fără activare, colțuri rotunjite (Windows 11)."""
    if not (_u32 and hwnd):
        return
    ex = _u32.GetWindowLongPtrW(hwnd, _GWL_EXSTYLE)
    _u32.SetWindowLongPtrW(hwnd, _GWL_EXSTYLE, (ex | _WS_EX_TOOLWINDOW | _WS_EX_NOACTIVATE) & ~_WS_EX_APPWINDOW)
    try:
        pref = ctypes.c_int(2)          # DWMWA_WINDOW_CORNER_PREFERENCE = 33, DWMWCP_ROUND = 2
        ctypes.windll.dwmapi.DwmSetWindowAttribute(wintypes.HWND(hwnd), 33, ctypes.byref(pref), ctypes.sizeof(pref))
    except Exception:
        pass


def _scale(hwnd: int) -> float:
    try:
        return max(1.0, _u32.GetDpiForWindow(hwnd) / 96)
    except Exception:
        return 1.0


OFF = -32000                           # „ascuns” = mutat în afara ecranului: fereastra rămâne vizibilă pentru WebView2
                                       # (una ascunsă cu ShowWindow nu-și mai desenează conținutul când e arătată nativ)


def show_noactivate(hwnd: int) -> bool:
    """Pune fereastra în colțul din dreapta-jos al zonei de lucru și o arată fără s-o activeze."""
    if not (_u32 and hwnd):
        return False
    area = wintypes.RECT()
    if not _u32.SystemParametersInfoW(0x30, 0, ctypes.byref(area), 0):      # SPI_GETWORKAREA
        return False
    rc = wintypes.RECT()
    _u32.GetWindowRect(hwnd, ctypes.byref(rc))
    w, h = rc.right - rc.left, rc.bottom - rc.top
    m = int(MARGIN * _scale(hwnd))
    x, y = area.right - w - m, area.bottom - h - m
    return bool(_u32.SetWindowPos(hwnd, _HWND_TOPMOST, x, y, 0, 0, _SWP_NOSIZE | _SWP_NOACTIVATE | _SWP_SHOWWINDOW))


def hide(hwnd: int) -> None:
    if _u32 and hwnd:
        _u32.SetWindowPos(hwnd, _HWND_TOPMOST, OFF, OFF, 0, 0, _SWP_NOSIZE | _SWP_NOACTIVATE)


def foreground() -> int:
    try:
        return int(_u32.GetForegroundWindow() or 0) if _u32 else 0
    except Exception:
        return 0


def give_focus_back(own: int, to: int) -> None:
    """Dacă fereastra notificării a primit focusul (la prima afișare), îl dă înapoi lui `to`."""
    if not (_u32 and own) or foreground() != own:
        return
    if to and _u32.IsWindow(to):
        _u32.SetForegroundWindow(to)


def is_shown(hwnd: int) -> bool:
    if not (_u32 and hwnd):
        return False
    rc = wintypes.RECT()
    _u32.GetWindowRect(hwnd, ctypes.byref(rc))
    return rc.left > OFF // 2 and bool(_u32.IsWindowVisible(hwnd))
