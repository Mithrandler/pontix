"""Detectare inactivitate (Windows). Fără input = și ecran blocat."""
from __future__ import annotations

from datetime import datetime, timedelta

from core import WORK


def idle_seconds() -> float:
    """Secunde de la ultimul input (tastatură/mouse); 0.0 dacă nu se poate afla."""
    try:
        import ctypes
        from ctypes import wintypes

        class LASTINPUTINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]

        info = LASTINPUTINFO()
        info.cbSize = ctypes.sizeof(LASTINPUTINFO)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
            return 0.0
        kernel = ctypes.windll.kernel32
        kernel.GetTickCount.restype = wintypes.DWORD
        return tick_diff_ms(kernel.GetTickCount(), info.dwTime) / 1000.0
    except Exception:
        return 0.0


def tick_diff_ms(now_tick: int, last_tick: int) -> int:
    """Diferența a două GetTickCount pe 32 de biți, cu depășire (wraparound)."""
    return (int(now_tick) - int(last_tick)) & 0xFFFFFFFF


class IdleTracker:
    """Detectează o perioadă de inactivitate în timpul lucrului."""

    def __init__(self, threshold_s: float) -> None:
        self.threshold_s = threshold_s
        self.idle_from: datetime | None = None

    def update(self, now: datetime, idle_s: float, status: str | None) -> dict | None:
        if status != WORK:
            self.idle_from = None
            return None
        if self.idle_from is None:
            if idle_s >= self.threshold_s:
                self.idle_from = now - timedelta(seconds=idle_s)
            return None
        if idle_s < 5:
            start, end = self.idle_from, now - timedelta(seconds=idle_s)
            self.idle_from = None
            return {"idle_from": start, "idle_to": end,
                    "minutes": int((end - start).total_seconds() // 60)}
        return None
