"""Scurtătură GLOBALĂ (Windows RegisterHotKey): Ctrl+Alt+Shift+P deschide popup-ul de confirmare a pontării.

Combinația cu trei modificatori e foarte rară (nu intră în conflict cu Windows, Office sau alte programe obișnuite).
Dacă e totuși ocupată de alt program, `start()` întoarce False și aplicația merge mai departe fără scurtătură.
Nu trimite nimic la server: doar cere confirmarea; pontarea se face abia după „Da" din popup.
"""
from __future__ import annotations

import ctypes
import threading
from ctypes import wintypes
from typing import Callable

MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_NOREPEAT = 0x0001, 0x0002, 0x0004, 0x4000
WM_HOTKEY, WM_QUIT = 0x0312, 0x0012
VK_P = 0x50
DEFAULT_LABEL = "Ctrl+Alt+Shift+P"


class GlobalHotkey:
    def __init__(self, callback: Callable[[], None], modifiers: int = MOD_CONTROL | MOD_ALT | MOD_SHIFT,
                 vk: int = VK_P, hotkey_id: int = 0x504F) -> None:
        self.callback, self.modifiers, self.vk, self.id = callback, modifiers, vk, hotkey_id
        self.registered = False
        self._tid = 0
        self._ready = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> bool:
        """Pornește firul cu bucla de mesaje și întoarce dacă scurtătura a fost înregistrată."""
        self._thread = threading.Thread(target=self._run, daemon=True, name="pontaj-hotkey")
        self._thread.start()
        self._ready.wait(2.0)
        return self.registered

    def stop(self) -> None:
        if self._tid:
            try:
                ctypes.windll.user32.PostThreadMessageW(self._tid, WM_QUIT, 0, 0)
            except Exception:
                pass

    def _run(self) -> None:
        user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
        self._tid = kernel32.GetCurrentThreadId()
        self.registered = bool(user32.RegisterHotKey(None, self.id, self.modifiers | MOD_NOREPEAT, self.vk))
        self._ready.set()
        if not self.registered:
            return
        msg = wintypes.MSG()
        try:
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == WM_HOTKEY and msg.wParam == self.id:
                    try:
                        self.callback()
                    except Exception:
                        pass
        finally:
            user32.UnregisterHotKey(None, self.id)
            self.registered = False
