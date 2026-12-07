"""贴图窗口：置顶、缩放、旋转、透明度、穿透、分组与拖拽。"""
from __future__ import annotations

import json
import math
import uuid

from PySide6.QtCore import QObject, QPoint, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QGuiApplication,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QTransform,
)
from PySide6.QtWidgets import QMenu, QWidget

from . import theme, winapi
from .config import CONFIG, pins_dir
from .files import copy_image_to_clipboard, save_image_dialog

MARGIN = 10
SESSION_FILE = pins_dir() / "session.json"


class PinWindow(QWidget):
    closed = Signal(object)

    def __init__(self, image: QImage, manager: "PinManager", center: QPoint | None = None):
        super().__init__(
            None,
            Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint,
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.OpenHandCursor)

        self.manager = manager
        self.image = image
        dpr = image.devicePixelRatio() or 1.0
        self.base_w = image.width() / dpr
        self.base_h = image.height() / dpr
        self._pixmap = QPixmap.fromImage(image)
        self._pixmap.setDevicePixelRatio(dpr)

        self.zoom = 1.0
        self.angle = 0.0
        self.flip_h = False
        self.flip_v = False
        self.group_id = uuid.uuid4().hex
        self.pass_through = False
        self._hover = False

        self._drag = False
        self._rotating = False
        self._rot_moved = False
        self._start_global = QPoint()
        self._start_pos = QPoint()
        self._angle0 = 0.0

        self._center: QPointF | None = None
        self._resize_window()

        if center is None:
            center = self._cursor_center()
        self._center = QPointF(center)
        self.move(
            int(round(center.x() - self.width() / 2)),
            int(round(center.y() - self.height() / 2)),
        )
        self._clamp_to_screen()
        self._sync_center()

    # ---------- 尺寸 ----------
    @staticmethod
    def _cursor_center() -> QPoint:
        from PySide6.QtGui import QCursor

        return QCursor.pos()

    def _resize_window(self) -> None:
        w0 = self.base_w * self.zoom
        h0 = self.base_h * self.zoom
        bounds = QTransform().rotate(self.angle).mapRect(
            QRectF(-w0 / 2, -h0 / 2, w0, h0)
        )
        new_w = max(40, int(math.ceil(bounds.width())) + MARGIN * 2)
        new_h = max(40, int(math.ceil(bounds.height())) + MARGIN * 2)
        self.resize(new_w, new_h)
        if self._center is not None:
            self.move(
                int(round(self._center.x() - new_w / 2)),
                int(round(self._center.y() - new_h / 2)),
            )

    def _sync_center(self) -> None:
        g = self.geometry()
        self._center = QPointF(g.x() + g.width() / 2.0, g.y() + g.height() / 2.0)

    def _clamp_to_screen(self) -> None:
        scr = QGuiApplication.screenAt(self.geometry().center()) or QGuiApplication.primaryScreen()
        if scr is None:
            return
        g = scr.availableGeometry()
        x = min(max(self.x(), g.left()), g.right() - self.width())
        y = min(max(self.y(), g.top()), g.bottom() - self.height())
        self.move(x, y)
        self._sync_center()

    def _content_rect(self) -> QRectF:
        w0 = self.base_w * self.zoom
        h0 = self.base_h * self.zoom
        return QRectF(-w0 / 2, -h0 / 2, w0, h0)

    # ---------- 绘制 ----------
    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        c = QPointF(self.width() / 2, self.height() / 2)
        r = self._content_rect()

        p.save()
        p.translate(c)
        p.rotate(self.angle)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 65))
        p.drawRoundedRect(r.translated(3, 4), 4, 4)
        p.restore()

        p.save()
        p.translate(c)
        p.rotate(self.angle)
        p.scale(self.zoom, self.zoom)
        if self.flip_h:
            p.scale(-1, 1)
        if self.flip_v:
            p.scale(1, -1)
        w = self.base_w
        h = self.base_h
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(-w / 2, -h / 2, w, h), 3, 3)
        p.setClipPath(clip)
        p.drawPixmap(QPointF(-w / 2, -h / 2), self._pixmap)
        p.restore()

        p.save()
        p.translate(c)
        p.rotate(self.angle)
        color = theme.accent_color() if self._hover else QColor(150, 150, 150, 220)
        p.setPen(QPen(color, 1.4))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(r, 3, 3)
        p.restore()
        p.end()

    # ---------- 鼠标 ----------
    def enterEvent(self, e):
        self._hover = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self.update()
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        self.activateWindow()
        self.setFocus()
        if e.button() == Qt.LeftButton:
            self._drag = True
            self._start_global = e.globalPosition().toPoint()
            self._start_pos = self.pos()
            self.setCursor(Qt.ClosedHandCursor)
        elif e.button() == Qt.RightButton:
            self._rotating = True
            self._rot_moved = False
            self._start_global = e.globalPosition().toPoint()
            self._angle0 = self.angle
            self._rot_cx = self._center.x() if self._center else self.geometry().center().x()
            self._rot_cy = self._center.y() if self._center else self.geometry().center().y()
        e.accept()

    def mouseMoveEvent(self, e):
        if self._drag:
            delta = e.globalPosition().toPoint() - self._start_global
            target = self._start_pos + delta
            step = target - self.pos()
            if step.manhattanLength() > 0:
                self.manager.move_group(self, step)
            e.accept()
            return
        if self._rotating:
            gp = e.globalPosition().toPoint()
            a0 = math.atan2(self._start_global.y() - self._rot_cy,
                            self._start_global.x() - self._rot_cx)
            a1 = math.atan2(gp.y() - self._rot_cy, gp.x() - self._rot_cx)
            delta = math.degrees(a1 - a0)
            new_angle = self._angle0 + delta
            if e.modifiers() & Qt.ShiftModifier:
                new_angle = round(new_angle / 15.0) * 15.0
            self.angle = new_angle
            if abs(delta) > 1.5:
                self._rot_moved = True
            self._resize_window()
            self.update()
            e.accept()
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self._drag:
            self._drag = False
            self.setCursor(Qt.OpenHandCursor)
            e.accept()
            return
        if e.button() == Qt.RightButton and self._rotating:
            self._rotating = False
            if not self._rot_moved:
                self._show_menu(e.globalPosition().toPoint())
            e.accept()
            return
        super().mouseReleaseEvent(e)

    def contextMenuEvent(self, e):
        e.accept()

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.close()
            e.accept()

    def wheelEvent(self, e):
        delta = e.angleDelta().y()
        if delta == 0:
            return
        if e.modifiers() & Qt.ControlModifier:
            step = 0.05 if delta > 0 else -0.05
            op = max(0.15, min(1.0, self.windowOpacity() + step))
            self.setWindowOpacity(op)
        else:
            factor = 1.12 if delta > 0 else 1 / 1.12
            self.zoom = max(0.05, min(8.0, self.zoom * factor))
            self._resize_window()
            self.update()
        e.accept()

    def keyPressEvent(self, e):
        key = e.key()
        mods = e.modifiers()
        if key in (Qt.Key_Escape, Qt.Key_Delete):
            self.close()
        elif key == Qt.Key_C and mods & Qt.ControlModifier:
            copy_image_to_clipboard(self.image)
        elif key == Qt.Key_S and mods & Qt.ControlModifier:
            save_image_dialog(self, self.image)
        elif key == Qt.Key_0 and mods & Qt.ControlModifier:
            self.zoom = 1.0
            self._resize_window()
            self.update()
        elif key == Qt.Key_R:
            self.angle += 90
            self._resize_window()
            self.update()
        elif key in (Qt.Key_Plus, Qt.Key_Equal):
            self.zoom = min(8.0, self.zoom * 1.15)
            self._resize_window()
            self.update()
        elif key == Qt.Key_Minus:
            self.zoom = max(0.05, self.zoom / 1.15)
            self._resize_window()
            self.update()
        elif key in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down):
            step = 10 if mods & Qt.ShiftModifier else 1
            dx = -step if key == Qt.Key_Left else step if key == Qt.Key_Right else 0
            dy = -step if key == Qt.Key_Up else step if key == Qt.Key_Down else 0
            self.move(self.pos() + QPoint(dx, dy))
            self._sync_center()
        else:
            super().keyPressEvent(e)

    def closeEvent(self, e):
        self.closed.emit(self)
        super().closeEvent(e)

    # ---------- 菜单 ----------
    def _show_menu(self, global_pos: QPoint) -> None:
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background:#2B2B2B; color:#E8E8E8; border:1px solid #505050; }"
            "QMenu::item { padding:6px 24px; }"
            f"QMenu::item:selected {{ background:{theme.accent_name()}; }}"
            "QMenu::separator { height:1px; background:#4A4A4A; margin:4px 8px; }"
        )
        menu.addAction("复制图片\tCtrl+C", lambda: copy_image_to_clipboard(self.image))
        menu.addAction("另存为…\tCtrl+S", lambda: save_image_dialog(self, self.image))
        menu.addSeparator()
        menu.addAction("向左旋转 90°", lambda: self._rotate(90))
        menu.addAction("向右旋转 90°", lambda: self._rotate(-90))
        menu.addAction("水平翻转", self._flip_h)
        menu.addAction("垂直翻转", self._flip_v)
        zoom_menu = menu.addMenu("缩放")
        for label, value in (("50%", 0.5), ("100%", 1.0), ("200%", 2.0), ("400%", 4.0)):
            zoom_menu.addAction(label, lambda v=value: self._set_zoom(v))
        alpha_menu = menu.addMenu("透明度")
        for label, value in (("100%", 1.0), ("80%", 0.8), ("60%", 0.6), ("40%", 0.4), ("20%", 0.2)):
            alpha_menu.addAction(label, lambda v=value: self.setWindowOpacity(v))
        group_menu = menu.addMenu("分组")
        group_menu.addAction("与上一张贴图同组", self._join_last_group)
        group_menu.addAction("独立分组", self._leave_group)
        menu.addSeparator()
        act = menu.addAction("鼠标穿透")
        act.setCheckable(True)
        act.setChecked(self.pass_through)
        act.toggled.connect(self.set_pass_through)
        menu.addAction("关闭当前贴图\tEsc", self.close)
        menu.addAction("关闭全部贴图", self.manager.close_all)
        menu.exec(global_pos)

    def _rotate(self, delta: float) -> None:
        self.angle += delta
        self._resize_window()
        self.update()

    def _flip_h(self) -> None:
        self.flip_h = not self.flip_h
        self.update()

    def _flip_v(self) -> None:
        self.flip_v = not self.flip_v
        self.update()

    def _set_zoom(self, value: float) -> None:
        self.zoom = value
        self._resize_window()
        self.update()

    def _join_last_group(self) -> None:
        prev = self.manager.previous_pin(self)
        if prev is not None:
            self.group_id = prev.group_id

    def _leave_group(self) -> None:
        self.group_id = uuid.uuid4().hex

    def set_pass_through(self, enabled: bool) -> None:
        self.pass_through = enabled
        self.setAttribute(Qt.WA_TransparentForMouseEvents, enabled)
        winapi.set_click_through(int(self.winId()), enabled)
        self.setCursor(Qt.ArrowCursor if enabled else Qt.OpenHandCursor)
        self.update()

    # ---------- 状态 ----------
    def session_data(self, index: int) -> dict | None:
        try:
            path = pins_dir() / f"pin_{index}_{uuid.uuid4().hex[:8]}.png"
            if not self.image.save(str(path), "PNG"):
                return None
            return {
                "file": path.name,
                "x": self.geometry().center().x(),
                "y": self.geometry().center().y(),
                "zoom": self.zoom,
                "angle": self.angle,
                "opacity": self.windowOpacity(),
                "flip_h": self.flip_h,
                "flip_v": self.flip_v,
                "group": self.group_id,
                "pass": self.pass_through,
                "dpr": self.image.devicePixelRatio() or 1.0,
            }
        except Exception:
            return None


class PinManager(QObject):
    def __init__(self) -> None:
        super().__init__()
        self.pins: list[PinWindow] = []

    def create_pin(self, image: QImage, center: QPoint | None = None) -> PinWindow:
        pin = PinWindow(image, self, center)
        self.pins.append(pin)
        pin.closed.connect(self._on_closed)
        pin.show()
        return pin

    def _on_closed(self, pin: PinWindow) -> None:
        if pin in self.pins:
            self.pins.remove(pin)

    def previous_pin(self, pin: PinWindow) -> PinWindow | None:
        try:
            idx = self.pins.index(pin)
        except ValueError:
            return None
        if idx > 0:
            return self.pins[idx - 1]
        return None

    def move_group(self, source: PinWindow, delta: QPoint) -> None:
        for pin in list(self.pins):
            if pin.group_id == source.group_id:
                pin.move(pin.pos() + delta)
                pin._sync_center()

    def hide_all(self) -> None:
        for pin in self.pins:
            pin.hide()

    def show_all(self) -> None:
        for pin in self.pins:
            pin.show()

    def close_all(self) -> None:
        for pin in list(self.pins):
            pin.close()

    def restore_mouse(self) -> int:
        count = 0
        for pin in self.pins:
            if pin.pass_through:
                count += 1
            pin.set_pass_through(False)
        return count

    # ---------- 会话恢复 ----------
    def save_session(self) -> None:
        data = []
        keep: set[str] = set()
        for i, pin in enumerate(self.pins):
            entry = pin.session_data(i)
            if entry:
                data.append(entry)
                keep.add(entry["file"])
        try:
            SESSION_FILE.write_text(
                json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8"
            )
            for f in pins_dir().glob("pin_*.png"):
                if f.name not in keep:
                    f.unlink(missing_ok=True)
        except Exception:
            pass

    def load_session(self) -> None:
        if not CONFIG["restore_pins"]:
            return
        try:
            if not SESSION_FILE.exists():
                return
            data = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
        except Exception:
            return
        for entry in data[:20]:
            try:
                path = pins_dir() / str(entry.get("file", ""))
                if not path.exists():
                    continue
                img = QImage(str(path))
                if img.isNull():
                    continue
                img.setDevicePixelRatio(float(entry.get("dpr", 1.0)) or 1.0)
                pin = self.create_pin(img, QPoint(int(entry.get("x", 400)), int(entry.get("y", 300))))
                pin.zoom = float(entry.get("zoom", 1.0))
                pin.angle = float(entry.get("angle", 0.0))
                pin.flip_h = bool(entry.get("flip_h", False))
                pin.flip_v = bool(entry.get("flip_v", False))
                pin.group_id = str(entry.get("group", pin.group_id))
                pin.setWindowOpacity(float(entry.get("opacity", 1.0)))
                pin._resize_window()
                pin.update()
                if entry.get("pass"):
                    pin.set_pass_through(True)
            except Exception:
                continue