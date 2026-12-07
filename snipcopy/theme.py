"""主题色：跟随系统强调色或使用自定义颜色。"""
from __future__ import annotations

import ctypes
import sys

from PySide6.QtGui import QColor

from .config import CONFIG

FALLBACK = QColor("#2D8CFF")


def _normalize(color: QColor) -> QColor:
    if not color.isValid():
        return QColor(FALLBACK)
    h, s, l, a = color.getHsl()
    if s < 25:
        return QColor(FALLBACK)
    # 保证选区边框、选中按钮在深色/浅色背景下都可见
    l = max(110, min(200, l))
    color.setHsl(h, s, l)
    return color


def system_accent() -> QColor:
    """读取 Windows 系统强调色（优先注册表 AccentColor）。"""
    if sys.platform != "win32":
        return QColor(FALLBACK)
    # 注册表 AccentColor 为 0xAABBGGRR
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\DWM"
        ) as k:
            value = winreg.QueryValueEx(k, "AccentColor")[0]
        r = value & 0xFF
        g = (value >> 8) & 0xFF
        b = (value >> 16) & 0xFF
        color = _normalize(QColor(r, g, b))
        if color.isValid():
            return color
    except Exception:
        pass
    # 回退：DWM 玻璃着色色
    try:
        dwmapi = ctypes.WinDLL("dwmapi")
        color = ctypes.c_uint32(0)
        opaque = ctypes.c_int(0)
        dwmapi.DwmGetColorizationColor(
            ctypes.byref(color), ctypes.byref(opaque)
        )
        value = color.value
        r = (value >> 16) & 0xFF
        g = (value >> 8) & 0xFF
        b = value & 0xFF
        return _normalize(QColor(r, g, b))
    except Exception:
        return QColor(FALLBACK)


def accent_color() -> QColor:
    value = str(CONFIG.get("theme_color", "system") or "system")
    if value.lower() == "system":
        return system_accent()
    color = QColor(value)
    return color if color.isValid() else QColor(FALLBACK)


def accent_name() -> str:
    return accent_color().name()