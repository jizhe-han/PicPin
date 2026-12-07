"""Win32 原生接口封装：DPI、窗口检测、全局热键。"""
from __future__ import annotations

import ctypes
import os
from ctypes import wintypes
from typing import List, Tuple

user32 = ctypes.WinDLL("user32", use_last_error=True)
dwmapi = ctypes.WinDLL("dwmapi", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

# ---------- 常量 ----------
WM_HOTKEY = 0x0312

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_TRANSPARENT = 0x00000020
WS_EX_LAYERED = 0x00080000

GA_ROOT = 2

DWMWA_CLOAKED = 14
DWMWA_EXTENDED_FRAME_BOUNDS = 9

DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = ctypes.c_void_p(-4)
PROCESS_PER_MONITOR_DPI_AWARE = 2

# ---------- 结构体与函数签名 ----------
class RECT(ctypes.Structure):
    _fields_ = [
        ("left", wintypes.LONG),
        ("top", wintypes.LONG),
        ("right", wintypes.LONG),
        ("bottom", wintypes.LONG),
    ]


class POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


class MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", RECT),
        ("rcWork", RECT),
        ("dwFlags", wintypes.DWORD),
    ]


WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
MONITORENUMPROC = ctypes.WINFUNCTYPE(
    wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(RECT), wintypes.LPARAM
)

user32.EnumDisplayMonitors.argtypes = [
    wintypes.HDC, ctypes.POINTER(RECT), MONITORENUMPROC, wintypes.LPARAM
]
user32.EnumDisplayMonitors.restype = wintypes.BOOL
user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MONITORINFO)]
user32.GetMonitorInfoW.restype = wintypes.BOOL

user32.WindowFromPoint.argtypes = [POINT]
user32.WindowFromPoint.restype = wintypes.HWND
user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetAncestor.restype = wintypes.HWND
user32.GetForegroundWindow.restype = wintypes.HWND
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsWindowVisible.restype = wintypes.BOOL
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(RECT)]
user32.GetWindowRect.restype = wintypes.BOOL
user32.EnumWindows.argtypes = [WNDENUMPROC, wintypes.LPARAM]
user32.EnumWindows.restype = wintypes.BOOL
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.GetCursorPos.argtypes = [ctypes.POINTER(POINT)]
user32.GetCursorPos.restype = wintypes.BOOL
user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
user32.RegisterHotKey.restype = wintypes.BOOL
user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
user32.UnregisterHotKey.restype = wintypes.BOOL
user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetClassNameW.restype = ctypes.c_int
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowTextW.restype = ctypes.c_int
user32.SetWindowPos.argtypes = [
    wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT,
]
user32.SetWindowPos.restype = wintypes.BOOL
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.SetForegroundWindow.restype = wintypes.BOOL

try:
    user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]

    def _get_exstyle(hwnd: int) -> int:
        return int(user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE))
except AttributeError:  # pragma: no cover - 32 位系统
    def _get_exstyle(hwnd: int) -> int:
        return int(user32.GetWindowLongW(hwnd, GWL_EXSTYLE))


dwmapi.DwmGetWindowAttribute.argtypes = [
    wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD
]
dwmapi.DwmGetWindowAttribute.restype = ctypes.c_long


def set_dpi_awareness() -> None:
    """在 QApplication 创建前调用，保证截图为物理像素。"""
    try:
        user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        user32.SetProcessDpiAwarenessContext.restype = wintypes.BOOL
        if user32.SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2):
            return
    except Exception:
        pass
    try:
        shcore = ctypes.WinDLL("shcore")
        shcore.SetProcessDpiAwareness(PROCESS_PER_MONITOR_DPI_AWARE)
        return
    except Exception:
        pass
    try:
        user32.SetProcessDPIAware()
    except Exception:
        pass


def enum_monitors() -> List[Tuple[int, int, int, int]]:
    """枚举显示器（物理像素矩形）。"""
    result: List[Tuple[int, int, int, int]] = []

    @MONITORENUMPROC
    def _cb(hmon, _hdc, _lprect, _lparam):
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        if user32.GetMonitorInfoW(hmon, ctypes.byref(info)):
            r = info.rcMonitor
            result.append((r.left, r.top, r.right, r.bottom))
        return True

    try:
        user32.EnumDisplayMonitors(None, None, _cb, 0)
    except Exception:
        pass
    return result


def get_cursor_pos() -> Tuple[int, int]:
    pt = POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return int(pt.x), int(pt.y)


def cursor_pos() -> Tuple[int, int]:
    pt = POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return int(pt.x), int(pt.y)


def window_at(x: int, y: int) -> int:
    """返回光标下最深的窗口句柄（可能是子控件）。"""
    hwnd = user32.WindowFromPoint(POINT(int(x), int(y)))
    return int(hwnd or 0)


user32.ChildWindowFromPointEx.argtypes = [wintypes.HWND, POINT, wintypes.UINT]
user32.ChildWindowFromPointEx.restype = wintypes.HWND
user32.ScreenToClient.argtypes = [wintypes.HWND, ctypes.POINTER(POINT)]
user32.ScreenToClient.restype = wintypes.BOOL


def root_window(hwnd: int) -> int:
    if not hwnd:
        return 0
    root = user32.GetAncestor(hwnd, GA_ROOT)
    return int(root or hwnd)


def child_window_at(root: int, screen_x: int, screen_y: int) -> int:
    """在指定顶层窗口内找到光标下最深的子控件（屏幕物理坐标）。"""
    cur = root
    best = root
    for _ in range(10):
        pt = POINT(int(screen_x), int(screen_y))
        if not user32.ScreenToClient(cur, ctypes.byref(pt)):
            break
        child = user32.ChildWindowFromPointEx(
            cur, pt, 0x0001 | 0x0002 | 0x0004  # SKIPINVISIBLE | SKIPDISABLED | SKIPTRANSPARENT
        )
        child = int(child or 0)
        if not child or child == cur:
            break
        best = child
        cur = child
    return best


def window_pid(hwnd: int) -> int:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return int(pid.value)


def window_class_name(hwnd: int) -> str:
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def window_title(hwnd: int) -> str:
    buf = ctypes.create_unicode_buffer(512)
    user32.GetWindowTextW(hwnd, buf, 512)
    return buf.value


def is_cloaked(hwnd: int) -> bool:
    val = wintypes.DWORD()
    try:
        hr = dwmapi.DwmGetWindowAttribute(
            hwnd, DWMWA_CLOAKED, ctypes.byref(val), ctypes.sizeof(val)
        )
        return hr == 0 and val.value != 0
    except Exception:
        return False


def window_rect(hwnd: int) -> Tuple[int, int, int, int]:
    """返回窗口可见边界（物理像素）。优先使用 DWM 扩展边框，排除阴影。"""
    rect = RECT()
    try:
        hr = dwmapi.DwmGetWindowAttribute(
            hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(rect), ctypes.sizeof(rect)
        )
        if hr == 0 and rect.right > rect.left and rect.bottom > rect.top:
            return rect.left, rect.top, rect.right, rect.bottom
    except Exception:
        pass
    if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return rect.left, rect.top, rect.right, rect.bottom
    return 0, 0, 0, 0


def foreground_window() -> int:
    return int(user32.GetForegroundWindow() or 0)


def enum_windows(exclude_pid: int | None = None) -> List[Tuple[int, Tuple[int, int, int, int]]]:
    """枚举可见、未最小化、非工具窗口的顶层窗口（物理像素矩形）。"""
    if exclude_pid is None:
        exclude_pid = os.getpid()
    result: List[Tuple[int, Tuple[int, int, int, int]]] = []

    @WNDENUMPROC
    def _cb(hwnd, _lparam):
        try:
            if not user32.IsWindowVisible(hwnd):
                return True
            if window_pid(hwnd) == exclude_pid:
                return True
            ex = _get_exstyle(hwnd)
            if ex & WS_EX_TOOLWINDOW:
                return True
            if is_cloaked(hwnd):
                return True
            l, t, r, b = window_rect(hwnd)
            if r - l < 32 or b - t < 32:
                return True
            cls = window_class_name(hwnd)
            if cls in ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
                return True
            result.append((int(hwnd), (l, t, r, b)))
        except Exception:
            pass
        return True

    try:
        user32.EnumWindows(_cb, 0)
    except Exception:
        pass
    return result


# ---------- 全局热键 ----------
_VK_NAMES = {
    "PRINTSCREEN": 0x2C,
    "PAUSE": 0x13,
    "SCROLLLOCK": 0x91,
    "INSERT": 0x2D,
    "DELETE": 0x2E,
    "HOME": 0x24,
    "END": 0x23,
    "PAGEUP": 0x21,
    "PAGEDOWN": 0x22,
    "SPACE": 0x20,
    "TAB": 0x09,
    "ENTER": 0x0D,
    "ESC": 0x1B,
    "ESCAPE": 0x1B,
    "BACKSPACE": 0x08,
}
for _i in range(1, 25):
    _VK_NAMES[f"F{_i}"] = 0x6F + _i


def key_to_vk(name: str) -> int | None:
    name = name.strip().upper()
    if name in _VK_NAMES:
        return _VK_NAMES[name]
    if len(name) == 1 and name.isalnum():
        return ord(name)
    return None


def parse_hotkey(text: str) -> Tuple[int, int] | None:
    """'Ctrl+Alt+A' -> (modifiers, vk)"""
    if not text:
        return None
    mods = 0
    vk = None
    for part in text.split("+"):
        p = part.strip()
        low = p.lower()
        if low in ("ctrl", "control"):
            mods |= MOD_CONTROL
        elif low == "alt":
            mods |= MOD_ALT
        elif low == "shift":
            mods |= MOD_SHIFT
        elif low in ("win", "super", "meta"):
            mods |= MOD_WIN
        else:
            vk = key_to_vk(p)
    if vk is None:
        return None
    return mods | MOD_NOREPEAT, vk


def register_hotkey(hotkey_id: int, text: str) -> bool:
    parsed = parse_hotkey(text)
    if not parsed:
        return False
    mods, vk = parsed
    try:
        user32.UnregisterHotKey(None, hotkey_id)
        return bool(user32.RegisterHotKey(None, hotkey_id, mods, vk))
    except Exception:
        return False


def unregister_hotkey(hotkey_id: int) -> None:
    try:
        user32.UnregisterHotKey(None, hotkey_id)
    except Exception:
        pass


def open_startup(enable: bool, command: str) -> bool:
    """写注册表 HKCU Run 实现开机启动。"""
    import winreg

    key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    app_key = "PicPin"
    legacy_keys = ("SnipCopy",)
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as k:
            if enable:
                winreg.SetValueEx(k, app_key, 0, winreg.REG_SZ, command)
            else:
                try:
                    winreg.DeleteValue(k, app_key)
                except FileNotFoundError:
                    pass
            for old in legacy_keys:
                try:
                    winreg.DeleteValue(k, old)
                except FileNotFoundError:
                    pass
        return True
    except Exception:
        return False


_MUTEX_HANDLE = None


def acquire_single_instance(name: str = "PicPin_SingleInstance") -> bool:
    """创建命名互斥体；返回 True 表示当前进程是第一个实例。

    句柄保存在模块级变量中，进程退出时由系统释放。
    """
    global _MUTEX_HANDLE
    try:
        kernel32.CreateMutexW.argtypes = [
            ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR
        ]
        kernel32.CreateMutexW.restype = wintypes.HANDLE
        _MUTEX_HANDLE = kernel32.CreateMutexW(None, False, name)
        err = ctypes.get_last_error()
        return err != 183  # ERROR_ALREADY_EXISTS
    except Exception:
        return True


def set_click_through(hwnd: int, enabled: bool) -> bool:
    """直接修改 WS_EX_TRANSPARENT，实现可即时开关的鼠标穿透。"""
    try:
        user32.SetWindowLongPtrW.argtypes = [
            wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t
        ]
        user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
        ex = _get_exstyle(hwnd)
        if enabled:
            ex |= WS_EX_TRANSPARENT
        else:
            ex &= ~WS_EX_TRANSPARENT
        user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, ex)
        # 让窗口样式立即生效
        user32.SetWindowPos(
            hwnd, None, 0, 0, 0, 0,
            0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020,  # NOSIZE|NOMOVE|NOZORDER|NOACTIVATE|FRAMECHANGED
        )
        return True
    except Exception:
        return False