"""用 QPainter 动态绘制图标，避免依赖外部资源文件。"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)


def _new_painter(size: int = 24):
    pm = QPixmap(size * 2, size * 2)
    pm.fill(Qt.transparent)
    pm.setDevicePixelRatio(2.0)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.TextAntialiasing, True)
    return pm, p


def _pen(color: QColor, w: float = 1.8) -> QPen:
    pen = QPen(color, w)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    return pen


def _draw(p: QPainter, name: str, c: QColor) -> None:
    p.setPen(_pen(c, 1.7))
    p.setBrush(Qt.NoBrush)

    if name in ("select", "move"):
        path = QPainterPath()
        path.moveTo(7, 3.5)
        path.lineTo(17.5, 13.5)
        path.lineTo(12.6, 14.4)
        path.lineTo(15.6, 20.2)
        path.lineTo(13.0, 21.4)
        path.lineTo(10.1, 15.7)
        path.lineTo(6.6, 19.2)
        path.closeSubpath()
        p.drawPath(path)

    elif name == "rect":
        p.drawRoundedRect(QRectF(3.5, 5.5, 17, 13), 1.5, 1.5)

    elif name == "ellipse":
        p.drawEllipse(QRectF(3.5, 5.5, 17, 13))

    elif name == "arrow":
        p.drawLine(QPointF(4, 20), QPointF(18.5, 5.5))
        head = QPolygonF([QPointF(19.5, 4.5), QPointF(19.2, 11.2), QPointF(12.9, 5.0)])
        p.setBrush(c)
        p.drawPolygon(head)
        p.setBrush(Qt.NoBrush)

    elif name == "line":
        p.drawLine(QPointF(4.5, 19.5), QPointF(19.5, 4.5))

    elif name == "pen":
        p.drawLine(QPointF(5.5, 18.5), QPointF(15.5, 8.5))
        nib = QPolygonF([QPointF(4.0, 20.0), QPointF(4.6, 15.6), QPointF(8.4, 19.4)])
        p.setBrush(c)
        p.drawPolygon(nib)
        p.setBrush(Qt.NoBrush)
        p.drawLine(QPointF(15.5, 8.5), QPointF(17.5, 6.5))

    elif name == "highlight":
        pen = _pen(QColor(c.red(), c.green(), c.blue(), 150), 5.5)
        pen.setCapStyle(Qt.FlatCap)
        p.setPen(pen)
        p.drawLine(QPointF(5.5, 17.5), QPointF(18.5, 6.5))
        p.setPen(_pen(c, 1.6))
        p.drawLine(QPointF(5.5, 20.5), QPointF(9.0, 20.5))

    elif name == "text":
        f = QFont("Microsoft YaHei", 13)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(2, 3, 20, 18), Qt.AlignCenter, "T")

    elif name == "mosaic":
        rects = [
            (4, 4), (9, 4), (14, 4),
            (4, 9), (9, 9), (14, 9),
            (4, 14), (9, 14), (14, 14),
        ]
        for i, (x, y) in enumerate(rects):
            col = QColor(c)
            col.setAlpha(70 + (i % 3) * 60)
            p.fillRect(QRectF(x, y, 4.2, 4.2), col)

    elif name == "blur":
        path = QPainterPath()
        path.moveTo(12, 3.5)
        path.cubicTo(6.5, 10.5, 5.0, 12.6, 5.0, 15.2)
        path.cubicTo(5.0, 19.1, 8.1, 21.0, 12.0, 21.0)
        path.cubicTo(15.9, 21.0, 19.0, 19.1, 19.0, 15.2)
        path.cubicTo(19.0, 12.6, 17.5, 10.5, 12.0, 3.5)
        p.drawPath(path)
        p.drawLine(QPointF(8.3, 15.6), QPointF(15.7, 15.6))
        p.drawLine(QPointF(9.3, 18.0), QPointF(14.7, 18.0))

    elif name == "badge":
        p.drawEllipse(QRectF(4, 4, 16, 16))
        f = QFont("Segoe UI", 10)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(4, 3.2, 16, 16), Qt.AlignCenter, "A")

    elif name == "eraser":
        p.save()
        p.translate(12, 12)
        p.rotate(-38)
        p.drawRoundedRect(QRectF(-7.5, -4.2, 15, 8.4), 1.8, 1.8)
        p.drawLine(QPointF(-0.6, -4.2), QPointF(-0.6, 4.2))
        p.restore()

    elif name in ("undo", "redo"):
        p.save()
        if name == "redo":
            p.translate(24, 0)
            p.scale(-1, 1)
        path = QPainterPath()
        path.moveTo(18.5, 18.0)
        path.cubicTo(19.0, 11.0, 15.0, 7.0, 8.0, 7.2)
        p.drawPath(path)
        head = QPolygonF([QPointF(9.6, 3.9), QPointF(9.6, 10.6), QPointF(4.5, 7.3)])
        p.setBrush(c)
        p.drawPolygon(head)
        p.restore()

    elif name == "copy":
        p.drawRoundedRect(QRectF(8.5, 3.5, 12, 14), 1.6, 1.6)
        path = QPainterPath()
        path.addRoundedRect(QRectF(3.5, 7.5, 12, 13), 1.6, 1.6)
        p.drawPath(path)

    elif name == "save":
        p.drawRoundedRect(QRectF(3.5, 4.5, 17, 16), 1.4, 1.4)
        p.drawRect(QRectF(7.5, 4.5, 9, 5))
        p.drawRoundedRect(QRectF(6.5, 13.5, 11, 7), 1.0, 1.0)

    elif name == "pin":
        path = QPainterPath()
        path.moveTo(8.2, 3.6)
        path.lineTo(15.8, 3.6)
        path.lineTo(14.6, 9.5)
        path.lineTo(18.4, 13.2)
        path.lineTo(5.6, 13.2)
        path.lineTo(9.4, 9.5)
        path.closeSubpath()
        p.setBrush(c)
        p.drawPath(path)
        p.setBrush(Qt.NoBrush)
        p.setPen(_pen(c, 1.6))
        p.drawLine(QPointF(12, 13.4), QPointF(12, 20.5))

    elif name == "edit":
        dash = QPen(c, 1.4)
        dash.setStyle(Qt.DashLine)
        p.setPen(dash)
        p.setBrush(Qt.NoBrush)
        p.drawRect(QRectF(3.5, 3.5, 17, 17))
        path = QPainterPath()
        path.moveTo(9.5, 8.5)
        path.lineTo(17.0, 16.0)
        path.lineTo(13.2, 16.7)
        path.lineTo(15.2, 20.5)
        path.lineTo(13.2, 21.4)
        path.lineTo(11.2, 17.6)
        path.lineTo(8.4, 20.4)
        path.closeSubpath()
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        p.drawPath(path)

    elif name == "ocr":
        p.drawRoundedRect(QRectF(4.5, 3.8, 15, 16.4), 1.5, 1.5)
        p.drawLine(QPointF(7.6, 8.2), QPointF(16.4, 8.2))
        p.drawLine(QPointF(7.6, 11.6), QPointF(16.4, 11.6))
        p.drawLine(QPointF(7.6, 15.0), QPointF(13.0, 15.0))
        p.drawLine(QPointF(15.2, 18.4), QPointF(15.2, 20.6))
        p.drawLine(QPointF(15.2, 20.6), QPointF(17.4, 20.6))

    elif name == "close":
        p.drawLine(QPointF(6, 6), QPointF(18, 18))
        p.drawLine(QPointF(18, 6), QPointF(6, 18))

    elif name == "check":
        path = QPainterPath()
        path.moveTo(4.5, 12.5)
        path.lineTo(9.5, 17.5)
        path.lineTo(19.5, 6.5)
        p.setPen(_pen(c, 2.2))
        p.drawPath(path)

    elif name == "fill":
        p.setBrush(QColor(c.red(), c.green(), c.blue(), 55))
        p.drawRoundedRect(QRectF(4.5, 5.5, 15, 13), 1.5, 1.5)
        p.setBrush(Qt.NoBrush)
        p.setPen(_pen(c, 1.2))
        for i in range(-13, 14, 4):
            p.drawLine(QPointF(4.5 + i, 18.5), QPointF(4.5 + i + 6, 5.5))

    elif name in ("settings", "gear"):
        p.drawEllipse(QRectF(8.5, 8.5, 7, 7))
        for i in range(8):
            a = math.radians(i * 45)
            p.drawLine(
                QPointF(12 + 8.0 * math.cos(a), 12 + 8.0 * math.sin(a)),
                QPointF(12 + 5.5 * math.cos(a), 12 + 5.5 * math.sin(a)),
            )

    elif name == "history":
        p.drawEllipse(QRectF(3.5, 3.5, 17, 17))
        p.drawLine(QPointF(12, 7), QPointF(12, 12))
        p.drawLine(QPointF(12, 12), QPointF(15.5, 14.5))

    elif name == "snip":
        p.setPen(_pen(c, 1.7))
        # 四角
        for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
            cx = 12 + sx * 8.5
            cy = 12 + sy * 8.5
            p.drawLine(QPointF(cx, cy), QPointF(cx - sx * 4.5, cy))
            p.drawLine(QPointF(cx, cy), QPointF(cx, cy - sy * 4.5))
        p.setBrush(c)
        p.drawEllipse(QRectF(9.5, 9.5, 5, 5))
        p.setBrush(Qt.NoBrush)

    else:
        p.drawRoundedRect(QRectF(4, 4, 16, 16), 2, 2)


def icon(name: str, color: str | QColor = "#E8E8E8", size: int = 24) -> QIcon:
    c = QColor(color) if not isinstance(color, QColor) else QColor(color)
    pm, p = _new_painter(size)
    _draw(p, name, c)
    p.end()
    return QIcon(pm)


def app_icon_image(size: int = 256) -> QImage:
    """应用图标：红橙渐变 + 白色取景框 + 图钉。"""
    from PySide6.QtGui import QImage, QLinearGradient

    img = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)

    margin = size * 0.04
    grad = QLinearGradient(0, 0, size, size)
    grad.setColorAt(0.0, QColor("#FF8A4C"))
    grad.setColorAt(1.0, QColor("#DE342B"))
    p.setPen(Qt.NoPen)
    p.setBrush(grad)
    p.drawRoundedRect(
        QRectF(margin, margin, size - margin * 2, size - margin * 2),
        size * 0.20,
        size * 0.20,
    )

    frame = QPen(QColor(255, 255, 255, 235), size * 0.032)
    frame.setJoinStyle(Qt.RoundJoin)
    p.setPen(frame)
    p.setBrush(Qt.NoBrush)
    p.drawRoundedRect(
        QRectF(size * 0.18, size * 0.22, size * 0.64, size * 0.54),
        size * 0.035,
        size * 0.035,
    )

    white = QColor("#FFFFFF")
    p.setPen(Qt.NoPen)
    p.setBrush(white)
    p.drawEllipse(QRectF(size * 0.40, size * 0.29, size * 0.20, size * 0.20))

    body = QPainterPath()
    body.moveTo(size * 0.425, size * 0.465)
    body.lineTo(size * 0.575, size * 0.465)
    body.lineTo(size * 0.540, size * 0.605)
    body.lineTo(size * 0.460, size * 0.605)
    body.closeSubpath()
    p.drawPath(body)

    needle = QPen(white, size * 0.026)
    needle.setCapStyle(Qt.RoundCap)
    p.setPen(needle)
    p.drawLine(QPointF(size * 0.5, size * 0.60), QPointF(size * 0.5, size * 0.735))
    p.end()
    return img


def tray_icon(size: int = 32) -> QIcon:
    img = app_icon_image(size * 2)
    pm = QPixmap.fromImage(img)
    pm.setDevicePixelRatio(2.0)
    return QIcon(pm)