"""历史截图管理。"""
from __future__ import annotations

import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon, QImage, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .config import CONFIG, history_dir
from . import theme


class HistoryManager:
    def __init__(self) -> None:
        self.dir = history_dir()

    def add(self, image: QImage) -> Path:
        name = datetime.now().strftime("snip_%Y%m%d_%H%M%S_") + f"{int(time.time() * 1000) % 1000:03d}.png"
        path = self.dir / name
        try:
            image.save(str(path), "PNG")
        except Exception:
            pass
        self.trim()
        return path

    def files(self) -> list[Path]:
        try:
            items = [p for p in self.dir.glob("*.png") if p.is_file()]
        except Exception:
            return []
        items.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        return items

    def trim(self) -> None:
        try:
            limit = max(10, int(CONFIG["history_limit"]))
            files = self.files()
            for p in files[limit:]:
                p.unlink(missing_ok=True)
        except Exception:
            pass

    def remove(self, path: Path) -> None:
        try:
            path.unlink(missing_ok=True)
        except Exception:
            pass

    def clear(self) -> None:
        for p in self.files():
            self.remove(p)


class _ThumbButton(QToolButton):
    doubleClicked = Signal()
    contextRequested = Signal(object)  # QPoint

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        self.setIconSize(QSize(180, 110))
        self.setFixedSize(196, 152)
        self.setContextMenuPolicy(Qt.CustomContextMenu)

    def mouseDoubleClickEvent(self, e):
        self.doubleClicked.emit()
        super().mouseDoubleClickEvent(e)


class HistoryDialog(QDialog):
    pinRequested = Signal(str)

    def __init__(self, manager: HistoryManager, parent: QWidget | None = None):
        super().__init__(parent)
        self.manager = manager
        self.setWindowTitle("截图历史")
        self.resize(840, 600)
        self.setStyleSheet(
            "QDialog { background:#262626; }"
            "QLabel { color:#DDD; }"
            "QPushButton { background:#3A3A3A; color:#EEE; border:1px solid #4E4E4E;"
            " border-radius:4px; padding:5px 12px; }"
            "QPushButton:hover { background:#474747; }"
            "QScrollArea { border:none; background:#262626; }"
            "QToolButton { color:#CCC; border:1px solid transparent; border-radius:4px; }"
            "QToolButton:hover { background:#333; border-color:#4E4E4E; }"
        )

        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.info = QLabel("")
        top.addWidget(self.info)
        top.addStretch(1)
        lay.addLayout(top)

        self.scroll = QScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.container = QWidget()
        self.grid = QGridLayout(self.container)
        self.grid.setContentsMargins(8, 8, 8, 8)
        self.grid.setSpacing(10)
        self.scroll.setWidget(self.container)
        lay.addWidget(self.scroll, 1)

        bottom = QHBoxLayout()
        bottom.addStretch(1)
        for text, slot in (
            ("打开所在文件夹", self._open_dir),
            ("清空历史", self._clear),
            ("关闭", self.close),
        ):
            btn = QPushButton(text, self)
            btn.clicked.connect(slot)
            bottom.addWidget(btn)
        lay.addLayout(bottom)

        self.reload()

    def reload(self) -> None:
        while self.grid.count():
            item = self.grid.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        files = self.manager.files()
        self.info.setText(f"共 {len(files)} 张（最多保留 {CONFIG['history_limit']} 张）")
        if not files:
            hint = QLabel("暂无历史截图")
            hint.setAlignment(Qt.AlignCenter)
            self.grid.addWidget(hint, 0, 0, 1, 4)
            return

        for i, path in enumerate(files):
            btn = _ThumbButton(self.container)
            pm = QPixmap(str(path))
            if not pm.isNull():
                thumb = pm.scaled(
                    180, 110, Qt.KeepAspectRatio, Qt.SmoothTransformation
                )
                btn.setIcon(QIcon(thumb))
                btn.setToolTip(f"{path.name}\n{pm.width()} × {pm.height()}")
            ts = datetime.fromtimestamp(path.stat().st_mtime).strftime("%m-%d %H:%M:%S")
            btn.setText(ts)
            btn.doubleClicked.connect(lambda p=path: self._pin(p))
            btn.customContextMenuRequested.connect(
                lambda pos, p=path, b=btn: self._menu(p, b.mapToGlobal(pos))
            )
            self.grid.addWidget(btn, i // 4, i % 4)

        self.grid.setRowStretch(self.grid.rowCount(), 1)

    def _menu(self, path: Path, global_pos) -> None:
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background:#2B2B2B; color:#E8E8E8; border:1px solid #505050; }"
            "QMenu::item { padding:6px 22px; }"
            f"QMenu::item:selected {{ background:{theme.accent_name()}; }}"
        )
        menu.addAction("贴到屏幕上", lambda: self._pin(path))
        menu.addAction("复制到剪贴板", lambda: self._copy(path))
        menu.addSeparator()
        menu.addAction("删除", lambda: self._delete(path))
        menu.addAction("打开所在文件夹", self._open_dir)
        menu.exec(global_pos)

    def _pin(self, path: Path) -> None:
        self.pinRequested.emit(str(path))

    def _copy(self, path: Path) -> None:
        from PySide6.QtGui import QGuiApplication

        img = QImage(str(path))
        if not img.isNull():
            QGuiApplication.clipboard().setImage(img)

    def _delete(self, path: Path) -> None:
        self.manager.remove(path)
        self.reload()

    def _clear(self) -> None:
        if QMessageBox.question(self, "清空历史", "确定要删除全部历史截图吗？") == QMessageBox.Yes:
            self.manager.clear()
            self.reload()

    def _open_dir(self) -> None:
        import os

        os.startfile(str(self.manager.dir))