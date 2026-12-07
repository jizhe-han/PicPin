"""屏幕捕获与坐标辅助。"""
from __future__ import annotations

from typing import List, Tuple

from PySide6.QtCore import QPointF, QRect, QRectF
from PySide6.QtGui import QColor, QGuiApplication, QPixmap, QScreen

Shot = Tuple[QScreen, QPixmap]


def capture_screens() -> List[Shot]:
    shots: List[Shot] = []
    for screen in QGuiApplication.screens():
        try:
            pm = screen.grabWindow(0)
        except Exception:
            pm = QPixmap()
        if pm.isNull():
            continue
        pm.setDevicePixelRatio(screen.devicePixelRatio())
        shots.append((screen, pm))
    return shots


def virtual_rect(shots: List[Shot] | None = None) -> QRect:
    rect = QRect()
    screens = [s for s, _ in shots] if shots else QGuiApplication.screens()
    for screen in screens:
        rect = rect.united(screen.geometry())
    return rect


def screen_at(global_point: QPointF | QRect) -> QScreen | None:
    if isinstance(global_point, QRect):
        pt = global_point.center()
    else:
        pt = global_point.toPoint()
    return QGuiApplication.screenAt(pt) or QGuiApplication.primaryScreen()


def color_at(shots: List[Shot], global_point: QPointF) -> QColor:
    for screen, pm in shots:
        g = screen.geometry()
        if not g.contains(global_point.toPoint()):
            continue
        dpr = screen.devicePixelRatio() or 1.0
        x = int((global_point.x() - g.left()) * dpr)
        y = int((global_point.y() - g.top()) * dpr)
        img = pm.toImage()
        if 0 <= x < img.width() and 0 <= y < img.height():
            return img.pixelColor(x, y)
    return QColor(0, 0, 0)