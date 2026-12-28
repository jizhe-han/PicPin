"""配置与路径管理。"""
from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

APP_NAME = "PicPin"
APP_VERSION = "1.0.3"

DEFAULTS = {
    "hotkey_snip": "F1",
    "hotkey_pin": "F3",
    "hotkey_passthrough": "Ctrl+Alt+T",
    "hotkey_restore": "Ctrl+Alt+R",
    "play_sound": True,
    "show_magnifier": True,
    "show_color": True,
    "magnifier_zoom": 8,
    "auto_save_history": True,
    "history_limit": 200,
    "save_dir": "",
    "last_save_dir": "",
    "image_format": "png",  # png / jpg / webp
    "jpeg_quality": 92,
    "start_on_boot": False,
    "restore_pins": True,
    "first_run": True,
    "tool_color": "#FF3B30",
    "tool_width": 3,
    "tool_font_size": 20,
    "theme_color": "system",
    "toolbar_two_rows": False,
}


def app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def data_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home())
    p = Path(base) / APP_NAME
    if not p.exists():
        legacy = Path(base) / "SnipCopy"
        if legacy.exists():
            try:
                shutil.copytree(legacy, p, dirs_exist_ok=True)
            except Exception:
                pass
    p.mkdir(parents=True, exist_ok=True)
    return p


def history_dir() -> Path:
    p = data_dir() / "history"
    p.mkdir(parents=True, exist_ok=True)
    return p


def pins_dir() -> Path:
    p = data_dir() / "pins"
    p.mkdir(parents=True, exist_ok=True)
    return p


def config_path() -> Path:
    return data_dir() / "config.json"


class Config:
    def __init__(self) -> None:
        self._data = dict(DEFAULTS)
        self.load()

    def load(self) -> None:
        try:
            raw = json.loads(config_path().read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                for k in DEFAULTS:
                    if k in raw:
                        self._data[k] = raw[k]
        except Exception:
            pass

    def save(self) -> None:
        try:
            config_path().write_text(
                json.dumps(self._data, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except Exception:
            pass

    def __getitem__(self, key: str):
        return self._data.get(key, DEFAULTS.get(key))

    def __setitem__(self, key: str, value) -> None:
        self._data[key] = value

    def get(self, key: str, default=None):
        return self._data.get(key, default)


CONFIG = Config()


def out_save_dir() -> Path:
    custom = str(CONFIG["save_dir"] or "").strip()
    if custom:
        p = Path(custom)
        try:
            p.mkdir(parents=True, exist_ok=True)
            return p
        except Exception:
            pass
    return history_dir()