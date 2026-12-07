"""全局热键（RegisterHotKey + Qt 原生事件过滤）。"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
from typing import Callable

from PySide6.QtCore import QAbstractNativeEventFilter

from . import winapi


class _HotkeyFilter(QAbstractNativeEventFilter):
    def __init__(self, callback: Callable[[int], None]):
        super().__init__()
        self.callback = callback

    def nativeEventFilter(self, event_type, message):
        try:
            et = bytes(event_type)
            if et in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
                msg = wintypes.MSG.from_address(int(message))
                if msg.message == winapi.WM_HOTKEY:
                    self.callback(int(msg.wParam))
        except Exception:
            pass
        return False, 0


class HotkeyManager:
    def __init__(self, app, callback: Callable[[int], None]):
        self._filter = _HotkeyFilter(callback)
        app.installNativeEventFilter(self._filter)
        self._registered: dict[int, str] = {}

    def bind(self, hotkey_id: int, sequence: str) -> bool:
        winapi.unregister_hotkey(hotkey_id)
        ok = winapi.register_hotkey(hotkey_id, sequence)
        if ok:
            self._registered[hotkey_id] = sequence
        else:
            self._registered.pop(hotkey_id, None)
        return ok

    def unbind_all(self) -> None:
        for hotkey_id in list(self._registered):
            winapi.unregister_hotkey(hotkey_id)
        self._registered.clear()