from __future__ import annotations

import sys
import ctypes
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter, QObject, Signal


class _Win32HotkeyFilter(QAbstractNativeEventFilter):
    def __init__(self, hotkey_id: int, callback) -> None:
        super().__init__()
        self.hotkey_id = hotkey_id
        self.callback = callback

    def nativeEventFilter(self, event_type, message):
        try:
            address = int(message)
            msg = ctypes.cast(address, ctypes.POINTER(wintypes.MSG)).contents
            if msg.message == 0x0312 and msg.wParam == self.hotkey_id:  # WM_HOTKEY
                self.callback()
                return True, 0
        except (TypeError, ValueError, OSError):
            pass
        return False, 0


class GlobalHotkey(QObject):
    activated = Signal()

    HOTKEY_ID = 0x4C58
    MOD_ALT = 0x0001
    MOD_CONTROL = 0x0002
    MOD_SHIFT = 0x0004
    MOD_WIN = 0x0008
    MOD_NOREPEAT = 0x4000

    def __init__(self, app, shortcut: str = "Ctrl+Shift+A") -> None:
        super().__init__()
        self.app = app
        self.shortcut = shortcut
        self._filter = None
        self.registered = False

    def register(self) -> tuple[bool, str]:
        if sys.platform != "win32":
            return False, "全局热键仅在 Windows 上启用；可使用工具栏截图按钮。"
        parts = self.shortcut.replace(" ", "").split("+")
        modifiers = self.MOD_NOREPEAT
        key = None
        mapping = {"CTRL": self.MOD_CONTROL, "CONTROL": self.MOD_CONTROL,
                   "SHIFT": self.MOD_SHIFT, "ALT": self.MOD_ALT, "WIN": self.MOD_WIN}
        for part in parts:
            upper = part.upper()
            if upper in mapping:
                modifiers |= mapping[upper]
            elif len(part) == 1:
                key = ord(part.upper())
            elif upper.startswith("F") and upper[1:].isdigit():
                key = 0x70 + int(upper[1:]) - 1
        if key is None:
            return False, f"无法解析快捷键：{self.shortcut}"
        user32 = ctypes.windll.user32
        if not user32.RegisterHotKey(None, self.HOTKEY_ID, modifiers, key):
            return False, f"快捷键 {self.shortcut} 注册失败，可能已被其他软件占用。"
        self._filter = _Win32HotkeyFilter(self.HOTKEY_ID, self.activated.emit)
        self.app.installNativeEventFilter(self._filter)
        self.registered = True
        return True, f"全局热键已启用：{self.shortcut}"

    def unregister(self) -> None:
        if sys.platform == "win32" and self.registered:
            try:
                ctypes.windll.user32.UnregisterHotKey(None, self.HOTKEY_ID)
            except Exception:
                pass
        if self._filter is not None:
            self.app.removeNativeEventFilter(self._filter)
        self.registered = False
