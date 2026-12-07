"""截图叠加层：选区、放大镜、取色、窗口检测、标注工具与工具栏。"""
from __future__ import annotations

import os

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QGuiApplication,
    QIcon,
    QImage,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QMenu,
    QTextEdit,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from . import icons, theme, winapi
from .config import CONFIG
from .items import Shape, draw_shape, hit_test, measure_text, render_annotations, shape_path
from .screen import Shot, color_at, screen_at, virtual_rect

COLORS = [
    "#FF3B30", "#FF9500", "#FFCC00", "#34C759", "#00C7BE",
    "#007AFF", "#5856D6", "#AF52DE", "#FF2D55", "#FFFFFF", "#000000",
]
WIDTHS = [1, 2, 3, 5, 8, 12]
FONT_SIZES = [12, 14, 16, 18, 20, 24, 28, 32, 40, 48]
TOOL_DEFS = [
    ("select", "选择", "拖动/移动选区"),
    ("edit", "编辑标注", "V"),
    ("rect", "矩形", "R"),
    ("ellipse", "椭圆", "E"),
    ("arrow", "箭头", "A"),
    ("line", "直线", "L"),
    ("pen", "画笔", "P"),
    ("highlight", "荧光笔", "H"),
    ("text", "文字", "T"),
    ("badge", "序号", "N"),
    ("mosaic", "马赛克", "M"),
    ("blur", "模糊", "B"),
    ("eraser", "橡皮擦", "X"),
]
HANDLE_PX = 6


class _TextEditor(QTextEdit):
    commitRequested = Signal()
    cancelRequested = Signal()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter) and e.modifiers() & Qt.ControlModifier:
            self.commitRequested.emit()
            e.accept()
            return
        if e.key() == Qt.Key_Escape:
            self.cancelRequested.emit()
            e.accept()
            return
        super().keyPressEvent(e)

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self.commitRequested.emit()


class Toolbar(QWidget):
    toolChanged = Signal(str)
    actionTriggered = Signal(str)
    colorChanged = Signal(QColor)
    widthChanged = Signal(float)
    fontSizeChanged = Signal(int)
    fillChanged = Signal(bool)

    def __init__(self, parent: QWidget, accent: QColor, two_rows: bool = False):
        super().__init__(parent)
        self.accent = QColor(accent)
        self.setObjectName("snipbar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFocusPolicy(Qt.NoFocus)
        self.setStyleSheet(
            "#snipbar { background: rgba(32,32,32,242); border: 1px solid #505050;"
            " border-radius: 9px; }"
            "QToolButton { border: none; border-radius: 5px; padding: 2px;"
            " background: transparent; }"
            "QToolButton:hover { background: #454545; }"
            f"QToolButton:checked {{ background: {self.accent.name()}; }}"
            "QToolButton:pressed { background: #1F6FE0; }"
        )
        outer = QVBoxLayout(self)
        outer.setContentsMargins(6, 4, 6, 4)
        outer.setSpacing(2)
        lay = QHBoxLayout()
        lay.setSpacing(2)
        outer.addLayout(lay)

        self._tool_buttons: dict[str, QToolButton] = {}
        for name, tip, key in TOOL_DEFS:
            btn = QToolButton(self)
            btn.setCheckable(True)
            btn.setFixedSize(30, 30)
            btn.setIconSize(QSize(19, 19))
            btn.setIcon(icons.icon(name))
            btn.setToolTip(f"{tip}" + (f"（{key}）" if len(key) == 1 else ""))
            btn.setFocusPolicy(Qt.NoFocus)
            btn.clicked.connect(lambda _=False, n=name: self._select_tool(n))
            lay.addWidget(btn)
            self._tool_buttons[name] = btn
        self._tool_buttons["select"].setChecked(True)

        lay.addWidget(self._sep())

        self.color_btn = QToolButton(self)
        self.color_btn.setFixedSize(30, 30)
        self.color_btn.setToolTip("颜色")
        self.color_btn.setFocusPolicy(Qt.NoFocus)
        self.color_btn.setIconSize(QSize(18, 18))
        self.color_btn.clicked.connect(self._show_colors)
        lay.addWidget(self.color_btn)

        self.width_btn = QToolButton(self)
        self.width_btn.setFixedSize(30, 30)
        self.width_btn.setToolTip("线宽 / 字号")
        self.width_btn.setFocusPolicy(Qt.NoFocus)
        self.width_btn.setIconSize(QSize(20, 20))
        self.width_btn.clicked.connect(self._show_widths)
        lay.addWidget(self.width_btn)

        self.fill_btn = QToolButton(self)
        self.fill_btn.setCheckable(True)
        self.fill_btn.setFixedSize(30, 30)
        self.fill_btn.setIconSize(QSize(19, 19))
        self.fill_btn.setIcon(icons.icon("fill"))
        self.fill_btn.setToolTip("填充")
        self.fill_btn.setFocusPolicy(Qt.NoFocus)
        self.fill_btn.toggled.connect(self.fillChanged.emit)
        lay.addWidget(self.fill_btn)

        lay.addWidget(self._sep())

        if two_rows:
            lay = QHBoxLayout()
            lay.setSpacing(2)
            outer.addLayout(lay)

        for name, tip in (("undo", "撤销 (Ctrl+Z)"), ("redo", "重做 (Ctrl+Y)")):
            btn = QToolButton(self)
            btn.setFixedSize(30, 30)
            btn.setIconSize(QSize(19, 19))
            btn.setIcon(icons.icon(name))
            btn.setToolTip(tip)
            btn.setFocusPolicy(Qt.NoFocus)
            btn.clicked.connect(lambda _=False, n=name: self.actionTriggered.emit(n))
            lay.addWidget(btn)

        lay.addWidget(self._sep())

        for name, tip in (
            ("ocr", "提取文字 (OCR)"),
            ("copy", "复制到剪贴板 (Enter)"),
            ("save", "另存为 (Ctrl+S)"),
            ("pin", "贴到屏幕上 (Ctrl+T)"),
            ("close", "取消 (Esc)"),
        ):
            btn = QToolButton(self)
            btn.setFixedSize(30, 30)
            btn.setIconSize(QSize(19, 19))
            btn.setIcon(icons.icon(name))
            btn.setToolTip(tip)
            btn.setFocusPolicy(Qt.NoFocus)
            btn.clicked.connect(lambda _=False, n=name: self.actionTriggered.emit(n))
            lay.addWidget(btn)

        self._tool = "select"
        self._color = QColor(CONFIG["tool_color"])
        self._width = float(CONFIG["tool_width"])
        self._font_size = int(CONFIG.get("tool_font_size", 20))
        self._refresh_color()
        self._refresh_width()
        self.width_btn.setToolTip("线宽")
        self.fill_btn.setEnabled(False)

    def _sep(self) -> QFrame:
        f = QFrame(self)
        f.setFixedSize(1, 20)
        f.setStyleSheet("background:#4A4A4A;")
        return f

    def _select_tool(self, name: str) -> None:
        self._tool = name
        for n, b in self._tool_buttons.items():
            b.setChecked(n == name)
        if name == "text":
            self.width_btn.setToolTip(f"字号（{self._font_size}px）")
            self.fill_btn.setEnabled(False)
        elif name in ("mosaic", "blur"):
            self.width_btn.setToolTip(f"笔刷大小（{8 + int(self._width) * 4}px）")
            self.fill_btn.setEnabled(False)
        else:
            self.width_btn.setToolTip(f"线宽（{int(self._width)}px）")
            self.fill_btn.setEnabled(name in ("rect", "ellipse"))
        self.toolChanged.emit(name)

    def set_tool(self, name: str) -> None:
        if name in self._tool_buttons:
            self._select_tool(name)

    def _refresh_color(self) -> None:
        pm = QPixmap(36, 36)
        pm.fill(Qt.transparent)
        pm.setDevicePixelRatio(2.0)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setPen(QPen(QColor("#DDDDDD"), 2))
        p.setBrush(self._color)
        p.drawRoundedRect(QRectF(3, 3, 12, 12), 3, 3)
        p.end()
        self.color_btn.setIcon(QIcon(pm))

    def _refresh_width(self) -> None:
        pm = QPixmap(40, 40)
        pm.fill(Qt.transparent)
        pm.setDevicePixelRatio(2.0)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setPen(QPen(QColor("#E8E8E8"), max(1.0, self._width)))
        p.drawLine(QPointF(5, 10), QPointF(15, 10))
        p.end()
        self.width_btn.setIcon(QIcon(pm))

    def _show_colors(self) -> None:
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background:#2B2B2B; color:#E8E8E8; border:1px solid #505050; }"
            "QMenu::item { padding:6px 22px; }"
            f"QMenu::item:selected {{ background:{self.accent.name()}; }}"
        )
        for c in COLORS:
            act = menu.addAction(c)
            pm = QPixmap(16, 16)
            pm.fill(QColor(c))
            act.setIcon(QIcon(pm))
            act.triggered.connect(lambda _=False, col=c: self._pick_color(QColor(col)))
        menu.exec(self.color_btn.mapToGlobal(QPoint(0, self.color_btn.height() + 2)))

    def _pick_color(self, color: QColor) -> None:
        self._color = color
        self._refresh_color()
        self.colorChanged.emit(color)

    def _show_widths(self) -> None:
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background:#2B2B2B; color:#E8E8E8; border:1px solid #505050; }"
            "QMenu::item { padding:6px 22px; }"
            f"QMenu::item:selected {{ background:{self.accent.name()}; }}"
        )
        if self._tool == "text":
            for size in FONT_SIZES:
                act = menu.addAction(f"{size} px")
                act.triggered.connect(lambda _=False, v=size: self._pick_font_size(v))
        else:
            for w in WIDTHS:
                act = menu.addAction(f"{w} px")
                act.triggered.connect(lambda _=False, v=w: self._pick_width(v))
        menu.exec(self.width_btn.mapToGlobal(QPoint(0, self.width_btn.height() + 2)))

    def _pick_width(self, w: int) -> None:
        self._width = float(w)
        self._refresh_width()
        if self._tool in ("mosaic", "blur"):
            self.width_btn.setToolTip(f"笔刷大小（{8 + int(w) * 4}px）")
        else:
            self.width_btn.setToolTip(f"线宽（{int(w)}px）")
        self.widthChanged.emit(float(w))

    def _pick_font_size(self, size: int) -> None:
        self._font_size = int(size)
        self.width_btn.setToolTip(f"字号（{int(size)}px）")
        self.fontSizeChanged.emit(int(size))

    def current_color(self) -> QColor:
        return QColor(self._color)

    def current_width(self) -> float:
        return self._width


class Overlay(QWidget):
    finished = Signal(QImage, str)  # (图片, copy/save/pin/ocr)
    color_copied = Signal(str)

    def __init__(self, shots: list[Shot]):
        super().__init__(
            None,
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool,
        )
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.accent = theme.accent_color()
        self.setCursor(Qt.ArrowCursor)

        self.shots = shots
        self.shot_images: list[QImage] = []
        for _screen, _pm in shots:
            try:
                self.shot_images.append(_pm.toImage())
            except Exception:
                self.shot_images.append(QImage())
        self.origin = virtual_rect(shots).topLeft()
        self.setGeometry(virtual_rect(shots))

        self._monitors = self._match_monitors()
        self._snap_edges = self._collect_edges()
        self._hover_windows = self._collect_windows()

        self.sel: QRectF | None = None
        self._drag_mode: str | None = None
        self._drag_start = QPointF()
        self._drag_sel0 = QRectF()
        self._move_offset = QPointF()
        self._resize_handle = ""
        self._hover_rect: QRectF | None = None
        self._hover_hwnd = 0
        self._press_pos = QPointF()
        self._moved = False

        self.tool = "select"
        self.color = QColor(CONFIG["tool_color"])
        self.stroke_width = float(CONFIG["tool_width"])
        self.font_size = int(CONFIG.get("tool_font_size", 20))
        self.filled = False
        self.items: list[Shape] = []
        self._undo_stack: list[list[Shape]] = []
        self._redo_stack: list[list[Shape]] = []
        self._current: Shape | None = None
        self._badge_index = 1
        self._erase_pushed = False

        self.selected_item: Shape | None = None
        self._item_drag: str | None = None
        self._item_handle = ""
        self._item_start = QPointF()
        self._item_rect0 = QRectF()
        self._item_points0: list[QPointF] = []
        self._item_undo_pushed = False

        self._text_edit: _TextEditor | None = None
        self._text_pos = QPointF()
        self._text_font_size = 20

        self._toast_text = ""
        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(self._clear_toast)

        self.toolbar = Toolbar(
            self,
            self.accent,
            bool(CONFIG.get("toolbar_two_rows", False)),
        )
        self.toolbar.hide()
        self.toolbar.toolChanged.connect(self._on_tool_changed)
        self.toolbar.actionTriggered.connect(self._on_action)
        self.toolbar.colorChanged.connect(self._on_color_changed)
        self.toolbar.widthChanged.connect(self._on_width_changed)
        self.toolbar.fontSizeChanged.connect(self._on_font_size_changed)
        self.toolbar.fillChanged.connect(self._on_fill_changed)

    # ---------- 窗口 / 坐标 ----------
    def _match_monitors(self):
        """把 Qt 的 QScreen 与 Win32 物理显示器矩形配对。"""
        result = []
        monitors = winapi.enum_monitors()
        screens = sorted(
            QGuiApplication.screens(),
            key=lambda s: (s.geometry().top(), s.geometry().left()),
        )
        monitors = sorted(monitors, key=lambda r: (r[1], r[0]))
        for i, scr in enumerate(screens):
            native = monitors[i] if i < len(monitors) else None
            result.append((scr, native))
        return result

    def _physical_to_local(self, rect: tuple[int, int, int, int]) -> QRectF | None:
        l, t, r, b = rect
        cx, cy = (l + r) / 2, (t + b) / 2
        picked = None
        for scr, native in self._monitors:
            if native and native[0] <= cx < native[2] and native[1] <= cy < native[3]:
                picked = (scr, native)
                break
        if picked is None:
            return None
        scr, native = picked
        dpr = scr.devicePixelRatio() or 1.0
        g = scr.geometry()
        x = g.left() + (l - native[0]) / dpr
        y = g.top() + (t - native[1]) / dpr
        w = (r - l) / dpr
        h = (b - t) / dpr
        return QRectF(x - self.origin.x(), y - self.origin.y(), w, h)

    def _global(self, local: QPointF) -> QPointF:
        return QPointF(local.x() + self.origin.x(), local.y() + self.origin.y())

    def _collect_edges(self) -> tuple[list[float], list[float]]:
        xs: list[float] = []
        ys: list[float] = []
        for scr, _ in self._monitors:
            g = scr.geometry().translated(-self.origin)
            xs += [g.left(), g.right() + 1]
            ys += [g.top(), g.bottom() + 1]
        for _hwnd, rect in winapi.enum_windows():
            lr = self._physical_to_local(rect)
            if lr and lr.width() > 4 and lr.height() > 4:
                xs += [lr.left(), lr.right() + 1]
                ys += [lr.top(), lr.bottom() + 1]
        return xs, ys

    def _snap(self, pos: QPointF, threshold: float = 7.0) -> QPointF:
        xs, ys = self._snap_edges
        x, y = pos.x(), pos.y()
        best_x = min(xs, key=lambda v: abs(v - x), default=None)
        best_y = min(ys, key=lambda v: abs(v - y), default=None)
        if best_x is not None and abs(best_x - x) <= threshold:
            x = best_x
        if best_y is not None and abs(best_y - y) <= threshold:
            y = best_y
        return QPointF(x, y)

    def _screen_shot_at(self, local_point: QPointF):
        gp = self._global(local_point)
        for (screen, _pm), img in zip(self.shots, self.shot_images):
            if screen.geometry().contains(gp.toPoint()):
                return screen, img
        return None, None

    def _color_at_local(self, local_point: QPointF) -> QColor:
        return color_at(self.shots, self._global(local_point))

    # ---------- 绘制 ----------
    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.setRenderHint(QPainter.Antialiasing, True)

        for screen, pm in self.shots:
            g = screen.geometry().translated(-self.origin)
            p.drawPixmap(QPointF(g.left(), g.top()), pm)

        p.fillRect(self.rect(), QColor(0, 0, 0, 112))

        if self.sel is None and self._hover_rect is not None:
            self._draw_bright(p, self._hover_rect)
            p.setPen(QPen(self.accent, 1.5))
            p.setBrush(Qt.NoBrush)
            p.drawRect(self._hover_rect.adjusted(-0.5, -0.5, 0.5, 0.5))
            self._draw_size_badge(p, self._hover_rect)

        if self.sel is not None:
            sel = self.sel.normalized()
            self._draw_bright(p, sel)
            self._draw_annotations(p, sel)
            if self.tool == "edit" and self.selected_item is not None:
                self._draw_item_selection(p)
            self._draw_guides(p, sel)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(self.accent, 1.2))
            p.drawRect(sel.adjusted(-0.5, -0.5, 0.5, 0.5))
            self._draw_handles(p, sel)
            self._draw_size_badge(p, sel)

        if CONFIG["show_magnifier"] or CONFIG["show_color"]:
            self._draw_magnifier(p)

        if self._toast_text:
            self._draw_toast(p)

        p.end()

    def _draw_bright(self, p: QPainter, rect: QRectF) -> None:
        p.save()
        p.setClipRect(rect)
        for screen, pm in self.shots:
            g = screen.geometry().translated(-self.origin)
            p.drawPixmap(QPointF(g.left(), g.top()), pm)
        p.restore()

    def _draw_annotations(self, p: QPainter, sel: QRectF) -> None:
        p.save()
        p.setClipRect(sel)
        for s in self.items:
            if s.kind in ("mosaic", "blur"):
                self._draw_effect_preview(p, s)
            else:
                draw_shape(p, s)
        if self._current is not None:
            if self._current.kind in ("mosaic", "blur"):
                self._draw_effect_preview(p, self._current)
            else:
                draw_shape(p, self._current)
        p.restore()

    def _draw_effect_preview(self, p: QPainter, s: Shape) -> None:
        path = shape_path(s)
        target = path.boundingRect().intersected(QRectF(self.rect()))
        if target.isEmpty():
            return
        p.save()
        p.setClipPath(path, Qt.IntersectClip)
        for (screen, _pm), img in zip(self.shots, self.shot_images):
            g = screen.geometry().translated(-self.origin)
            inter = target.intersected(QRectF(g))
            if inter.isEmpty():
                continue
            dpr = screen.devicePixelRatio() or 1.0
            src = QRectF(
                (inter.left() - g.left()) * dpr,
                (inter.top() - g.top()) * dpr,
                inter.width() * dpr,
                inter.height() * dpr,
            ).toAlignedRect()
            sub = img.copy(src)
            if sub.isNull():
                continue
            if s.kind == "mosaic":
                block = max(4, int(7 * dpr))
                small = sub.scaled(
                    max(1, src.width() // block),
                    max(1, src.height() // block),
                    Qt.IgnoreAspectRatio,
                    Qt.FastTransformation,
                )
                back = small.scaled(src.size(), Qt.IgnoreAspectRatio, Qt.FastTransformation)
                p.drawImage(inter, back)
            else:
                w = max(1, src.width() // 10)
                h = max(1, src.height() // 10)
                blurred = sub
                for _ in range(3):
                    blurred = blurred.scaled(
                        w, h, Qt.IgnoreAspectRatio, Qt.SmoothTransformation
                    ).scaled(src.size(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
                p.drawImage(inter, blurred)
        p.restore()

    def _draw_guides(self, p: QPainter, sel: QRectF) -> None:
        guide = QColor(self.accent)
        guide.setAlpha(110)
        pen = QPen(guide, 1, Qt.DashLine)
        p.setPen(pen)
        if self._drag_mode in ("new", "resize", "move"):
            p.drawLine(QPointF(sel.left(), 0), QPointF(sel.left(), self.height()))
            p.drawLine(QPointF(sel.right(), 0), QPointF(sel.right(), self.height()))
            p.drawLine(QPointF(0, sel.top()), QPointF(self.width(), sel.top()))
            p.drawLine(QPointF(0, sel.bottom()), QPointF(self.width(), sel.bottom()))

    def _draw_handles(self, p: QPainter, sel: QRectF) -> None:
        p.setPen(QPen(self.accent, 1.2))
        p.setBrush(QColor("#FFFFFF"))
        s = 7.0
        pts = [
            (sel.left(), sel.top()),
            (sel.right(), sel.top()),
            (sel.left(), sel.bottom()),
            (sel.right(), sel.bottom()),
            (sel.center().x(), sel.top()),
            (sel.center().x(), sel.bottom()),
            (sel.left(), sel.center().y()),
            (sel.right(), sel.center().y()),
        ]
        for x, y in pts:
            p.drawRect(QRectF(x - s / 2, y - s / 2, s, s))

    def _draw_item_selection(self, p: QPainter) -> None:
        item = self.selected_item
        if item is None or item not in self.items:
            return
        b = item.bounds()
        p.save()
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(self.accent, 1, Qt.DashLine))
        p.drawRect(b.adjusted(-2, -2, 2, 2))
        p.setPen(QPen(self.accent, 1.2))
        p.setBrush(QColor("#FFFFFF"))
        if item.kind in ("line", "arrow") and len(item.points) >= 2:
            for pt in (item.points[0], item.points[-1]):
                p.drawEllipse(pt, 4.5, 4.5)
        elif item.kind in ("rect", "ellipse", "badge"):
            s = 7.0
            for x, y in (
                (b.left(), b.top()), (b.right(), b.top()),
                (b.left(), b.bottom()), (b.right(), b.bottom()),
            ):
                p.drawRect(QRectF(x - s / 2, y - s / 2, s, s))
        p.restore()

    def _draw_size_badge(self, p: QPainter, rect: QRectF) -> None:
        text = f"{int(round(rect.width()))} × {int(round(rect.height()))}"
        font = QFont("Microsoft YaHei")
        font.setPixelSize(12)
        p.setFont(font)
        fm = QFontMetricsF(font)
        w = fm.horizontalAdvance(text) + 14
        h = fm.height() + 6
        x = rect.left()
        y = rect.top() - h - 6
        if y < 0:
            y = rect.top() + 6
        x = max(2.0, min(x, self.width() - w - 2))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 180))
        p.drawRoundedRect(QRectF(x, y, w, h), 4, 4)
        p.setPen(QPen(QColor("#FFFFFF")))
        p.drawText(QRectF(x, y, w, h), Qt.AlignCenter, text)

    def _draw_magnifier(self, p: QPainter) -> None:
        gp = winapi.cursor_pos()
        local = QPointF(gp[0] - self.origin.x(), gp[1] - self.origin.y())
        screen, img = self._screen_shot_at(local)
        if screen is None or img is None:
            return
        dpr = screen.devicePixelRatio() or 1.0
        g = screen.geometry()
        zoom = max(2, int(CONFIG["magnifier_zoom"] or 8))

        tw, th = 150.0, 106.0
        x = local.x() + 22
        y = local.y() + 22
        if x + tw > self.width():
            x = local.x() - tw - 22
        if y + th + 34 > self.height():
            y = local.y() - th - 22
        x = max(2.0, x)
        y = max(2.0, y)

        sx = (gp[0] - g.left()) * dpr
        sy = (gp[1] - g.top()) * dpr
        sw = tw / zoom * dpr
        sh = th / zoom * dpr
        src = QRectF(sx - sw / 2, sy - sh / 2, sw, sh)
        p.save()
        p.setRenderHint(QPainter.SmoothPixmapTransform, False)
        p.drawImage(QRectF(x, y, tw, th), img, src)
        p.setPen(QPen(self.accent, 1.5))
        p.setBrush(Qt.NoBrush)
        p.drawRect(QRectF(x, y, tw, th))
        # 十字线
        p.setPen(QPen(QColor(255, 255, 255, 190), 1))
        p.drawLine(QPointF(x + tw / 2, y), QPointF(x + tw / 2, y + th))
        p.drawLine(QPointF(x, y + th / 2), QPointF(x + tw, y + th / 2))
        p.setPen(QPen(QColor(0, 0, 0, 200), 1))
        p.drawRect(QRectF(x + tw / 2 - 5, y + th / 2 - 5, 10, 10))

        if CONFIG["show_color"]:
            color = img.pixelColor(int(min(max(sx, 0), img.width() - 1)),
                                   int(min(max(sy, 0), img.height() - 1)))
            hexname = color.name().upper()
            txt = f"{hexname}   RGB({color.red()}, {color.green()}, {color.blue()})"
            coord = f"x:{gp[0]}  y:{gp[1]}"
            font = QFont("Microsoft YaHei")
            font.setPixelSize(11)
            p.setFont(font)
            fm = QFontMetricsF(font)
            boxw = max(fm.horizontalAdvance(txt), fm.horizontalAdvance(coord)) + 34
            boxh = fm.height() * 2 + 12
            by = y + th + 4
            if by + boxh > self.height():
                by = y - boxh - 4
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 195))
            p.drawRoundedRect(QRectF(x, by, boxw, boxh), 4, 4)
            p.setBrush(color)
            p.setPen(QPen(QColor("#FFFFFF"), 1))
            p.drawRect(QRectF(x + 6, by + boxh / 2 - 7, 14, 14))
            p.setPen(QPen(QColor("#FFFFFF")))
            p.drawText(QRectF(x + 26, by + 3, boxw - 30, fm.height() + 2),
                       Qt.AlignVCenter, txt)
            p.setPen(QPen(QColor("#B8B8B8")))
            p.drawText(QRectF(x + 26, by + 3 + fm.height(), boxw - 30, fm.height() + 2),
                       Qt.AlignVCenter, coord)
        p.restore()

    def _draw_toast(self, p: QPainter) -> None:
        font = QFont("Microsoft YaHei")
        font.setPixelSize(13)
        p.setFont(font)
        fm = QFontMetricsF(font)
        w = fm.horizontalAdvance(self._toast_text) + 28
        h = fm.height() + 14
        x = (self.width() - w) / 2
        y = self.height() - h - 70
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 205))
        p.drawRoundedRect(QRectF(x, y, w, h), 6, 6)
        p.setPen(QPen(QColor("#FFFFFF")))
        p.drawText(QRectF(x, y, w, h), Qt.AlignCenter, self._toast_text)

    # ---------- 鼠标 ----------
    def mousePressEvent(self, e: QMouseEvent) -> None:
        self._commit_text()
        pos = e.position()
        self._press_pos = QPointF(pos)
        self._moved = False

        if e.button() == Qt.RightButton:
            if self.sel is not None:
                self.sel = None
                self.selected_item = None
                self.toolbar.hide()
                self._drag_mode = None
                self.update()
            else:
                self.close()
            return

        if e.button() != Qt.LeftButton:
            return

        if self.tool == "edit":
            item = None
            if self.selected_item is not None:
                h = self._item_handle_at(self.selected_item, pos)
                if h:
                    self._item_drag = "resize_item"
                    self._item_handle = h
                    self._item_start = QPointF(pos)
                    self._item_rect0 = QRectF(self.selected_item.rect)
                    self._item_points0 = [QPointF(p) for p in self.selected_item.points]
                    self._item_undo_pushed = False
                    return
            if self.sel is not None and self.sel.contains(pos):
                item = self._hit_item(pos)
            if item is not None:
                self.selected_item = item
                self._item_drag = "move_item"
                self._item_start = QPointF(pos)
                self._item_rect0 = QRectF(item.rect)
                self._item_points0 = [QPointF(p) for p in item.points]
                self._item_undo_pushed = False
                self.update()
                return
            self.selected_item = None
            self.update()

        if self.sel is not None:
            handle = self._handle_at(pos)
            if handle and self.tool in ("select", "edit"):
                self._drag_mode = "resize"
                self._resize_handle = handle
                self._drag_sel0 = QRectF(self.sel)
                self._drag_start = QPointF(pos)
                return
            if self.sel.contains(pos):
                if self.tool in ("select", "edit"):
                    self._drag_mode = "move"
                    self._move_offset = pos - self.sel.topLeft()
                    self._drag_sel0 = QRectF(self.sel)
                    return
                if self.tool == "eraser":
                    self._drag_mode = "erase"
                    self._erase_pushed = False
                    self._erase_at(pos)
                    return
                if self.tool == "text":
                    self._begin_text(pos)
                    return
                self._drag_mode = "draw"
                self._begin_shape(pos)
                return

        self._drag_mode = "new"
        self._drag_start = QPointF(pos)
        self.selected_item = None
        self.sel = QRectF(pos, pos)
        self.toolbar.hide()
        self.update()

    def mouseMoveEvent(self, e: QMouseEvent) -> None:
        pos = e.position()
        if (pos - self._press_pos).manhattanLength() > 3:
            self._moved = True

        if self._item_drag and self.selected_item is not None:
            item = self.selected_item
            delta = pos - self._item_start
            if delta.manhattanLength() >= 1 and not self._item_undo_pushed:
                self._push_undo()
                self._item_undo_pushed = True
            if self._item_drag == "move_item":
                item.rect = QRectF(self._item_rect0).translated(delta)
                item.points = [QPointF(p) + delta for p in self._item_points0]
            elif self._item_drag == "resize_item":
                if item.kind in ("line", "arrow") and item.points:
                    if self._item_handle == "p0":
                        item.points[0] = QPointF(pos)
                    else:
                        item.points[-1] = QPointF(pos)
                elif item.kind in ("rect", "ellipse", "badge"):
                    r = QRectF(self._item_rect0)
                    x1, y1, x2, y2 = r.left(), r.top(), r.right(), r.bottom()
                    h = self._item_handle
                    if "l" in h:
                        x1 = pos.x()
                    if "r" in h:
                        x2 = pos.x()
                    if "t" in h:
                        y1 = pos.y()
                    if "b" in h:
                        y2 = pos.y()
                    item.rect = QRectF(
                        QPointF(min(x1, x2), min(y1, y2)),
                        QPointF(max(x1, x2), max(y1, y2)),
                    )
            self.update()
            return

        if self._drag_mode == "new":
            end = self._snap(pos)
            rect = QRectF(self._drag_start, end).normalized()
            rect = rect.intersected(QRectF(self.rect()))
            self.sel = rect
            self.update()
            return

        if self._drag_mode == "move" and self.sel is not None:
            new_pos = pos - self._move_offset
            self.sel = QRectF(new_pos, self._drag_sel0.size())
            self._clamp_selection()
            self._place_toolbar()
            self.update()
            return

        if self._drag_mode == "resize" and self.sel is not None:
            self._resize_to(pos)
            self.update()
            return

        if self._drag_mode == "draw" and self._current is not None:
            s = self._current
            if s.kind in ("pen", "highlight", "mosaic", "blur"):
                step = max(2.0, getattr(s, "width", 3) / 5.0)
                if (s.points[-1] - pos).manhattanLength() >= step:
                    s.points.append(QPointF(pos))
            elif s.kind in ("line", "arrow"):
                s.points[-1] = QPointF(pos)
            else:
                s.rect = QRectF(self._drag_start, self._snap(pos)).normalized()
            self.update()
            return

        if self._drag_mode == "erase":
            self._erase_at(pos)
            self.update()
            return

        if self.sel is None:
            self._update_hover(pos)
            self._update_cursor(pos)
            self.update()
        else:
            self._update_cursor(pos)
            self.update()

    def mouseReleaseEvent(self, e: QMouseEvent) -> None:
        if e.button() != Qt.LeftButton:
            return
        if self._item_drag:
            self._item_drag = None
            self._item_undo_pushed = False
            self.update()
            return
        mode = self._drag_mode
        self._drag_mode = None

        if mode == "new":
            if self.sel is not None:
                if self.sel.width() < 3 or self.sel.height() < 3:
                    if self._hover_rect is not None:
                        self.sel = QRectF(self._hover_rect)
                    else:
                        scr = screen_at(self._global(e.position()))
                        if scr is not None:
                            self.sel = QRectF(scr.geometry().translated(-self.origin))
                self.sel = self.sel.normalized().intersected(QRectF(self.rect()))
            if self.sel is not None and (self.sel.width() >= 1 and self.sel.height() >= 1):
                self._place_toolbar()
                self.toolbar.show()
                self.toolbar.raise_()
            self.update()
            return

        if mode == "resize":
            if self.sel is not None:
                self.sel = self.sel.normalized().intersected(QRectF(self.rect()))
                self._place_toolbar()
            self.update()
            return

        if mode == "move":
            self._place_toolbar()
            self.update()
            return

        if mode == "draw" and self._current is not None:
            s = self._current
            self._current = None
            if self._shape_valid(s):
                self._push_undo()
                self.items.append(s)
                if s.kind == "badge":
                    self._badge_index = max(
                        [it.index for it in self.items if it.kind == "badge"] + [0]
                    ) + 1
            self.update()
            return

    def mouseDoubleClickEvent(self, e: QMouseEvent) -> None:
        if self.sel is not None and self.sel.contains(e.position()):
            self._finish("copy")

    def _shape_valid(self, s: Shape) -> bool:
        if s.kind in ("line", "arrow"):
            return len(s.points) >= 2 and (s.points[0] - s.points[-1]).manhattanLength() > 3
        if s.kind in ("pen", "highlight"):
            return len(s.points) >= 2
        if s.kind in ("mosaic", "blur"):
            return bool(s.points)
        if s.kind == "text":
            return bool(s.text.strip())
        return s.rect.width() > 2 and s.rect.height() > 2

    def _begin_shape(self, pos: QPointF) -> None:
        self._drag_start = QPointF(pos)
        base = Shape(
            kind=self.tool,
            color=QColor(self.color),
            width=self.stroke_width,
            filled=self.filled,
        )
        if self.tool in ("line", "arrow", "pen", "highlight", "mosaic", "blur"):
            base.points = [QPointF(pos)]
            if self.tool in ("line", "arrow"):
                base.points.append(QPointF(pos))
            elif self.tool in ("mosaic", "blur"):
                base.width = 8 + self.stroke_width * 4
        elif self.tool == "badge":
            d = 22 + self.stroke_width * 1.5
            base.rect = QRectF(pos.x() - d / 2, pos.y() - d / 2, d, d)
            base.index = self._badge_index
            base.width = self.stroke_width
            self._push_undo()
            self.items.append(base)
            self._badge_index += 1
            self._current = None
            self.update()
            return
        else:
            base.rect = QRectF(pos, QSize(0, 0))
        if self.tool == "text":
            self._begin_text(pos)
            return
        self._current = base

    def _resize_to(self, pos: QPointF) -> None:
        r = self._drag_sel0
        x1, y1, x2, y2 = r.left(), r.top(), r.right(), r.bottom()
        h = self._resize_handle
        if "l" in h:
            x1 = pos.x()
        if "r" in h:
            x2 = pos.x()
        if "t" in h:
            y1 = pos.y()
        if "b" in h:
            y2 = pos.y()
        rect = QRectF(QPointF(min(x1, x2), min(y1, y2)),
                      QPointF(max(x1, x2), max(y1, y2)))
        rect = rect.intersected(QRectF(self.rect()))
        if rect.width() >= 1 and rect.height() >= 1:
            self.sel = rect
            self._place_toolbar()

    def _handle_at(self, pos: QPointF) -> str:
        if self.sel is None:
            return ""
        r = self.sel
        t = HANDLE_PX
        near_l = abs(pos.x() - r.left()) <= t
        near_r = abs(pos.x() - r.right()) <= t
        near_t = abs(pos.y() - r.top()) <= t
        near_b = abs(pos.y() - r.bottom()) <= t
        inside = (r.left() - t <= pos.x() <= r.right() + t) and (
            r.top() - t <= pos.y() <= r.bottom() + t
        )
        if not inside:
            return ""
        if near_l and near_t:
            return "tl"
        if near_r and near_t:
            return "tr"
        if near_l and near_b:
            return "bl"
        if near_r and near_b:
            return "br"
        if near_l:
            return "l"
        if near_r:
            return "r"
        if near_t:
            return "t"
        if near_b:
            return "b"
        return ""

    def _hit_item(self, pos: QPointF) -> Shape | None:
        for item in reversed(self.items):
            if hit_test(item, pos):
                return item
        return None

    def _item_handle_at(self, item: Shape, pos: QPointF) -> str:
        b = item.bounds()
        if item.kind in ("line", "arrow") and len(item.points) >= 2:
            if (pos - item.points[0]).manhattanLength() <= 12:
                return "p0"
            if (pos - item.points[-1]).manhattanLength() <= 12:
                return "p1"
            return ""
        if item.kind in ("rect", "ellipse", "badge"):
            t = 8
            corners = {
                "tl": QPointF(b.left(), b.top()),
                "tr": QPointF(b.right(), b.top()),
                "bl": QPointF(b.left(), b.bottom()),
                "br": QPointF(b.right(), b.bottom()),
            }
            for name, pt in corners.items():
                if abs(pos.x() - pt.x()) <= t and abs(pos.y() - pt.y()) <= t:
                    return name
        return ""

    def _update_cursor(self, pos: QPointF) -> None:
        if self.tool == "edit":
            if self.selected_item is not None:
                h = self._item_handle_at(self.selected_item, pos)
                if h in ("tl", "br"):
                    self.setCursor(Qt.SizeFDiagCursor)
                    return
                if h in ("tr", "bl"):
                    self.setCursor(Qt.SizeBDiagCursor)
                    return
                if h in ("p0", "p1"):
                    self.setCursor(Qt.CrossCursor)
                    return
            if self._hit_item(pos) is not None:
                self.setCursor(Qt.SizeAllCursor)
                return
        if self.sel is not None:
            h = self._handle_at(pos)
            if h in ("l", "r"):
                self.setCursor(Qt.SizeHorCursor)
                return
            if h in ("t", "b"):
                self.setCursor(Qt.SizeVerCursor)
                return
            if h in ("tl", "br"):
                self.setCursor(Qt.SizeFDiagCursor)
                return
            if h in ("tr", "bl"):
                self.setCursor(Qt.SizeBDiagCursor)
                return
            if self.tool in ("select", "edit") and self.sel.contains(pos):
                self.setCursor(Qt.SizeAllCursor)
                return
        self.setCursor(
            Qt.ArrowCursor if self.tool in ("select", "edit") else Qt.CrossCursor
        )

    def _collect_windows(self) -> list[tuple[int, QRectF]]:
        windows: list[tuple[int, QRectF]] = []
        for hwnd, rect in winapi.enum_windows():
            lr = self._physical_to_local(rect)
            if lr is not None and lr.width() > 4 and lr.height() > 4:
                windows.append((hwnd, lr))
        return windows

    def _update_hover(self, pos: QPointF) -> None:
        gp = self._global(pos)
        hit = None
        for hwnd, lr in self._hover_windows:
            if lr.contains(pos):
                hit = (hwnd, lr)
                break
        if hit is None:
            self._hover_rect = None
            self._hover_hwnd = 0
            return
        hwnd, lr = hit
        child = winapi.child_window_at(hwnd, int(gp.x()), int(gp.y()))
        rect = lr
        target = hwnd
        if child and child != hwnd:
            cr = self._physical_to_local(winapi.window_rect(child))
            if cr is not None and cr.width() >= 16 and cr.height() >= 16:
                rect = cr
                target = child
        self._hover_rect = rect
        self._hover_hwnd = target

    def _erase_at(self, pos: QPointF) -> None:
        for i in range(len(self.items) - 1, -1, -1):
            if hit_test(self.items[i], pos):
                if not self._erase_pushed:
                    self._push_undo()
                    self._erase_pushed = True
                self.items.pop(i)
                break

    # ---------- 文本 ----------
    def _begin_text(self, pos: QPointF) -> None:
        self._commit_text()
        self._text_pos = QPointF(pos)
        self._text_font_size = self.font_size
        edit = _TextEditor(self)
        edit.setFocusPolicy(Qt.StrongFocus)
        edit.setFrameShape(QFrame.NoFrame)
        edit.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        edit.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        edit.setLineWrapMode(QTextEdit.NoWrap)
        edit.setStyleSheet(
            "QTextEdit { background: rgba(0,0,0,80);"
            f" border: 1px dashed {self.accent.name()}; padding: 2px; }}"
        )
        f = QFont("Microsoft YaHei")
        f.setPixelSize(self._text_font_size)
        edit.setFont(f)
        pal = edit.palette()
        pal.setColor(pal.ColorRole.Text, self.color)
        edit.setPalette(pal)
        edit.move(int(pos.x()) - 4, int(pos.y()) - 4)
        edit.resize(220, self._text_font_size + 20)
        edit.textChanged.connect(lambda: self._resize_text_edit(edit))
        edit.commitRequested.connect(self._commit_text)
        edit.cancelRequested.connect(self._cancel_text)
        edit.show()
        edit.setFocus()
        self._text_edit = edit

    def _resize_text_edit(self, edit: QTextEdit) -> None:
        try:
            doc = edit.document()
            doc.setTextWidth(-1)
            w = int(doc.idealWidth()) + 16
            w = max(80, min(w, self.width() - edit.x() - 8))
            doc.setTextWidth(w)
            h = int(doc.size().height()) + 10
            h = max(self._text_font_size + 14, min(h, self.height() - edit.y() - 8))
            edit.resize(w, h)
        except Exception:
            pass

    def _cancel_text(self) -> None:
        edit = self._text_edit
        if edit is None:
            return
        self._text_edit = None
        edit.hide()
        edit.deleteLater()
        self.setFocus()

    def _commit_text(self) -> None:
        edit = self._text_edit
        if edit is None:
            return
        self._text_edit = None
        text = edit.toPlainText()
        pos = QPointF(self._text_pos)
        edit.hide()
        edit.deleteLater()
        if text.strip():
            rect = QRectF(pos, measure_text(text, self._text_font_size))
            shape = Shape(
                kind="text",
                rect=rect,
                color=QColor(self.color),
                width=self.stroke_width,
                text=text,
                font_size=self._text_font_size,
            )
            self._push_undo()
            self.items.append(shape)
            self.update()
        if self.isActiveWindow() and QApplication.activePopupWidget() is None:
            self.setFocus()

    # ---------- 工具栏回调 ----------
    def _on_tool_changed(self, name: str) -> None:
        self._commit_text()
        self.tool = name
        if name != "edit":
            self.selected_item = None
        self.setCursor(Qt.ArrowCursor if name in ("select", "edit") else Qt.CrossCursor)
        self._place_toolbar()

    def _on_color_changed(self, color: QColor) -> None:
        self.color = QColor(color)
        CONFIG["tool_color"] = color.name()
        CONFIG.save()

    def _on_width_changed(self, w: float) -> None:
        self.stroke_width = w
        CONFIG["tool_width"] = int(w)
        CONFIG.save()

    def _on_font_size_changed(self, size: int) -> None:
        self.font_size = int(size)
        CONFIG["tool_font_size"] = int(size)
        CONFIG.save()
        if self._text_edit is not None:
            self._text_font_size = int(size)
            f = self._text_edit.font()
            f.setPixelSize(int(size))
            self._text_edit.setFont(f)
            self._resize_text_edit(self._text_edit)

    def _on_fill_changed(self, filled: bool) -> None:
        self.filled = filled

    def _on_action(self, action: str) -> None:
        if action == "undo":
            self.undo()
        elif action == "redo":
            self.redo()
        elif action == "close":
            self.close()
        else:
            self._finish(action)

    def _place_toolbar(self) -> None:
        if self.sel is None:
            self.toolbar.hide()
            return
        tb = self.toolbar
        tb.adjustSize()
        size = tb.sizeHint()
        w, h = size.width(), max(size.height(), 38)
        sel = self.sel
        x = int(sel.right() - w)
        y = int(sel.bottom() + 8)
        if y + h > self.height():
            y = int(sel.top() - h - 8)
        if y < 0:
            y = int(sel.top() + 8)
        x = max(0, min(x, self.width() - w))
        tb.move(x, y)
        tb.raise_()

    def _clamp_selection(self) -> None:
        if self.sel is None:
            return
        r = QRectF(self.sel)
        bounds = QRectF(self.rect())
        if r.left() < bounds.left():
            r.moveLeft(bounds.left())
        if r.top() < bounds.top():
            r.moveTop(bounds.top())
        if r.right() > bounds.right():
            r.moveRight(bounds.right())
        if r.bottom() > bounds.bottom():
            r.moveBottom(bounds.bottom())
        self.sel = r

    # ---------- 撤销 ----------
    def _push_undo(self) -> None:
        self._undo_stack.append([s.clone() for s in self.items])
        if len(self._undo_stack) > 50:
            self._undo_stack.pop(0)
        self._redo_stack.clear()

    def undo(self) -> None:
        self._commit_text()
        if not self._undo_stack:
            return
        self._redo_stack.append([s.clone() for s in self.items])
        self.items = self._undo_stack.pop()
        self.selected_item = None
        self._badge_index = max([it.index for it in self.items if it.kind == "badge"] + [0]) + 1
        self.update()

    def redo(self) -> None:
        if not self._redo_stack:
            return
        self._undo_stack.append([s.clone() for s in self.items])
        self.items = self._redo_stack.pop()
        self.selected_item = None
        self._badge_index = max([it.index for it in self.items if it.kind == "badge"] + [0]) + 1
        self.update()

    # ---------- 键盘 ----------
    def keyPressEvent(self, e: QKeyEvent) -> None:
        if self._text_edit is not None:
            if e.key() == Qt.Key_Escape:
                self._cancel_text()
            return
        key = e.key()
        mods = e.modifiers()
        if key in (Qt.Key_Delete, Qt.Key_Backspace) and self.selected_item is not None:
            self._push_undo()
            try:
                self.items.remove(self.selected_item)
            except ValueError:
                pass
            self.selected_item = None
            self.update()
            return
        if key == Qt.Key_Escape:
            if self.selected_item is not None:
                self.selected_item = None
                self.update()
            elif self.sel is not None:
                self.sel = None
                self.toolbar.hide()
                self.update()
            else:
                self.close()
        elif key in (Qt.Key_Return, Qt.Key_Enter):
            self._finish("copy")
        elif key == Qt.Key_C and mods == Qt.ControlModifier:
            self._finish("copy")
        elif key == Qt.Key_S and mods == Qt.ControlModifier:
            self._finish("save")
        elif key in (Qt.Key_T, Qt.Key_P) and mods == Qt.ControlModifier:
            self._finish("pin")
        elif key == Qt.Key_Z and mods & Qt.ControlModifier:
            if mods & Qt.ShiftModifier:
                self.redo()
            else:
                self.undo()
        elif key == Qt.Key_Y and mods & Qt.ControlModifier:
            self.redo()
        elif key == Qt.Key_A and mods & Qt.ControlModifier:
            gp = winapi.cursor_pos()
            scr = screen_at(QPointF(gp[0], gp[1]))
            if scr is not None:
                self.sel = QRectF(scr.geometry().translated(-self.origin))
                self._place_toolbar()
                self.toolbar.show()
                self.update()
        elif key == Qt.Key_C and mods == Qt.NoModifier:
            gp = winapi.cursor_pos()
            color = color_at(self.shots, QPointF(gp[0], gp[1]))
            QGuiApplication.clipboard().setText(color.name().upper())
            self.color_copied.emit(color.name().upper())
            self._toast(f"已复制颜色 {color.name().upper()}")
        elif key in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down) and self.sel is not None:
            step = 10 if mods & Qt.ShiftModifier else 1
            dx = -step if key == Qt.Key_Left else step if key == Qt.Key_Right else 0
            dy = -step if key == Qt.Key_Up else step if key == Qt.Key_Down else 0
            self.sel.translate(dx, dy)
            self._clamp_selection()
            self._place_toolbar()
            self.update()
        elif mods == Qt.NoModifier:
            mapping = {
                Qt.Key_R: "rect",
                Qt.Key_E: "ellipse",
                Qt.Key_A: "arrow",
                Qt.Key_L: "line",
                Qt.Key_P: "pen",
                Qt.Key_H: "highlight",
                Qt.Key_T: "text",
                Qt.Key_N: "badge",
                Qt.Key_M: "mosaic",
                Qt.Key_B: "blur",
                Qt.Key_X: "eraser",
                Qt.Key_V: "edit",
            }
            tool = mapping.get(key)
            if tool:
                self.toolbar.set_tool(tool)
        else:
            super().keyPressEvent(e)

    def wheelEvent(self, e) -> None:
        super().wheelEvent(e)

    def _toast(self, text: str) -> None:
        self._toast_text = text
        self._toast_timer.start(1400)
        self.update()

    def _clear_toast(self) -> None:
        self._toast_text = ""
        self.update()

    def showEvent(self, e) -> None:
        super().showEvent(e)
        self.activateWindow()
        self.raise_()
        self.setFocus()

    # ---------- 输出 ----------
    def _compose(self) -> QImage:
        region = (self.sel or QRectF(self.rect())).toAlignedRect().intersected(self.rect())
        if region.isEmpty():
            region = self.rect()
        scr = screen_at(self._global(QPointF(region.center())))
        scale = (scr.devicePixelRatio() if scr else 1.0) or 1.0
        img = QImage(
            max(1, int(round(region.width() * scale))),
            max(1, int(round(region.height() * scale))),
            QImage.Format_ARGB32_Premultiplied,
        )
        img.fill(Qt.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        for (screen, _pm), src_img in zip(self.shots, self.shot_images):
            g = screen.geometry().translated(-self.origin)
            inter = QRectF(region).intersected(QRectF(g))
            if inter.isEmpty():
                continue
            dpr = screen.devicePixelRatio() or 1.0
            src = QRectF(
                (inter.left() - g.left()) * dpr,
                (inter.top() - g.top()) * dpr,
                inter.width() * dpr,
                inter.height() * dpr,
            )
            dst = QRectF(
                (inter.left() - region.left()) * scale,
                (inter.top() - region.top()) * scale,
                inter.width() * scale,
                inter.height() * scale,
            )
            p.drawImage(dst, src_img, src)
        p.end()
        if self.items:
            render_annotations(img, self.items, QPointF(region.topLeft()), scale)
        img.setDevicePixelRatio(scale)
        return img

    def _finish(self, action: str) -> None:
        self._commit_text()
        if self.sel is None:
            self.sel = QRectF(self.rect())
        region = self.sel.toAlignedRect().intersected(self.rect())
        self.snip_region_global = QRect(
            region.topLeft() + self.origin, region.size()
        )
        img = self._compose()
        self.hide()
        self.finished.emit(img, action)
        self.close()