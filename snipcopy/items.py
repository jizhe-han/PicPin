"""标注图形数据模型与渲染。"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from PySide6.QtCore import QPointF, QRect, QRectF, QSizeF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QImage,
    QPainter,
    QPainterPath,
    QPainterPathStroker,
    QPen,
    QPolygonF,
    QTransform,
)

LINE_TOOLS = {"arrow", "line"}
FREEHAND_TOOLS = {"pen", "highlight"}
EFFECT_TOOLS = {"mosaic", "blur"}
RECT_TOOLS = {"rect", "ellipse", "text", "badge"}


@dataclass
class Shape:
    kind: str
    rect: QRectF = field(default_factory=QRectF)
    points: list[QPointF] = field(default_factory=list)
    color: QColor = field(default_factory=lambda: QColor("#FF3B30"))
    width: float = 3.0
    filled: bool = False
    text: str = ""
    font_size: int = 20
    index: int = 0

    def clone(self) -> "Shape":
        return Shape(
            kind=self.kind,
            rect=QRectF(self.rect),
            points=[QPointF(p) for p in self.points],
            color=QColor(self.color),
            width=self.width,
            filled=self.filled,
            text=self.text,
            font_size=self.font_size,
            index=self.index,
        )

    def bounds(self) -> QRectF:
        if self.kind in LINE_TOOLS and len(self.points) >= 2:
            return QRectF(self.points[0], self.points[-1]).normalized()
        if self.kind in FREEHAND_TOOLS or (self.kind in EFFECT_TOOLS and self.points):
            if not self.points:
                return QRectF(self.rect)
            path = QPainterPath(self.points[0])
            for p in self.points[1:]:
                path.lineTo(p)
            r = path.boundingRect()
            half = self.width / 2
            return r.adjusted(-half, -half, half, half)
        return QRectF(self.rect)


def measure_text(text: str, font_size: int) -> QSizeF:
    font = QFont("Microsoft YaHei")
    font.setPixelSize(int(font_size))
    fm = QFontMetricsF(font)
    lines = text.split("\n") if text else [""]
    width = max(fm.horizontalAdvance(line) for line in lines)
    height = fm.lineSpacing() * len(lines)
    return QSizeF(width + 4, height + 2)


def shape_path(shape: Shape) -> QPainterPath:
    """返回图形的覆盖区域（用于特效裁剪与命中范围）。"""
    if shape.points:
        path = QPainterPath(shape.points[0])
        for p in shape.points[1:]:
            path.lineTo(p)
        if len(shape.points) == 1:
            path.lineTo(shape.points[0] + QPointF(0.01, 0.01))
        stroker = QPainterPathStroker()
        stroker.setWidth(max(1.0, shape.width))
        stroker.setCapStyle(Qt.RoundCap)
        stroker.setJoinStyle(Qt.RoundJoin)
        return stroker.createStroke(path)
    path = QPainterPath()
    path.addRect(shape.rect)
    return path


def _point_seg_distance(pt: QPointF, a: QPointF, b: QPointF) -> float:
    ax, ay = a.x(), a.y()
    bx, by = b.x(), b.y()
    px, py = pt.x(), pt.y()
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return math.hypot(px - ax, py - ay)
    t = ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def hit_test(shape: Shape, pt: QPointF, tol: float = 6.0) -> bool:
    if shape.kind in FREEHAND_TOOLS:
        if not shape.points:
            return False
        if len(shape.points) == 1:
            return _point_seg_distance(pt, shape.points[0], shape.points[0]) <= shape.width + tol
        for a, b in zip(shape.points, shape.points[1:]):
            if _point_seg_distance(pt, a, b) <= shape.width + tol:
                return True
        return False
    if shape.kind in LINE_TOOLS:
        if len(shape.points) < 2:
            return False
        return _point_seg_distance(pt, shape.points[0], shape.points[-1]) <= shape.width + tol
    if shape.kind in EFFECT_TOOLS and shape.points:
        if len(shape.points) == 1:
            return _point_seg_distance(pt, shape.points[0], shape.points[0]) <= shape.width / 2 + tol
        for a, b in zip(shape.points, shape.points[1:]):
            if _point_seg_distance(pt, a, b) <= shape.width / 2 + tol:
                return True
        return False
    return shape.rect.contains(pt)


def draw_shape(p: QPainter, s: Shape) -> None:
    if s.kind in ("mosaic", "blur"):
        return
    color = QColor(s.color)
    pen = QPen(color, max(1.0, s.width))
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)

    if s.kind == "rect":
        p.setPen(pen)
        if s.filled:
            fill = QColor(color)
            fill.setAlpha(45)
            p.setBrush(fill)
        else:
            p.setBrush(Qt.NoBrush)
        p.drawRect(s.rect)

    elif s.kind == "ellipse":
        p.setPen(pen)
        if s.filled:
            fill = QColor(color)
            fill.setAlpha(45)
            p.setBrush(fill)
        else:
            p.setBrush(Qt.NoBrush)
        p.drawEllipse(s.rect)

    elif s.kind == "line":
        if len(s.points) >= 2:
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawLine(s.points[0], s.points[-1])

    elif s.kind == "arrow":
        if len(s.points) >= 2:
            a, b = s.points[0], s.points[-1]
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawLine(a, b)
            angle = math.atan2(b.y() - a.y(), b.x() - a.x())
            head = max(10.0, 4.0 * s.width + 6.0)
            spread = math.radians(26)
            p1 = QPointF(
                b.x() - head * math.cos(angle - spread),
                b.y() - head * math.sin(angle - spread),
            )
            p2 = QPointF(
                b.x() - head * math.cos(angle + spread),
                b.y() - head * math.sin(angle + spread),
            )
            p.setBrush(color)
            p.setPen(Qt.NoPen)
            p.drawPolygon(QPolygonF([b, p1, p2]))

    elif s.kind == "pen":
        if len(s.points) >= 2:
            path = QPainterPath(s.points[0])
            for pt in s.points[1:]:
                path.lineTo(pt)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)
        elif len(s.points) == 1:
            p.setPen(pen)
            p.drawPoint(s.points[0])

    elif s.kind == "highlight":
        if len(s.points) >= 2:
            hl = QColor(color)
            hl.setAlpha(90)
            hp = QPen(hl, max(6.0, s.width * 3.5))
            hp.setCapStyle(Qt.RoundCap)
            hp.setJoinStyle(Qt.RoundJoin)
            path = QPainterPath(s.points[0])
            for pt in s.points[1:]:
                path.lineTo(pt)
            p.setPen(hp)
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)

    elif s.kind == "text":
        p.setPen(QPen(color))
        font = QFont("Microsoft YaHei")
        font.setPixelSize(int(s.font_size))
        p.setFont(font)
        lines = s.text.split("\n")
        fm = p.fontMetrics()
        y = s.rect.top() + fm.ascent()
        for line in lines:
            p.drawText(QPointF(s.rect.left(), y), line)
            y += fm.lineSpacing()

    elif s.kind == "badge":
        r = s.rect
        p.setPen(QPen(QColor("#FFFFFF"), 2.0))
        p.setBrush(color)
        p.drawEllipse(r)
        font = QFont("Segoe UI")
        font.setPixelSize(int(max(10, r.height() * 0.55)))
        font.setBold(True)
        p.setFont(font)
        p.setPen(QPen(QColor("#FFFFFF")))
        p.drawText(r, Qt.AlignCenter, str(s.index))


def apply_effect(
    image: QImage, shape: Shape, origin: QPointF, scale: float, mode: str
) -> None:
    """按图形的笔刷形状应用马赛克/模糊。"""
    path = shape_path(shape)
    transform = QTransform()
    transform.scale(scale, scale)
    transform.translate(-origin.x(), -origin.y())
    dev_path = transform.map(path)
    rd = dev_path.boundingRect().toAlignedRect().intersected(
        QRect(0, 0, image.width(), image.height())
    )
    if rd.width() < 2 or rd.height() < 2:
        return
    sub = image.copy(rd)
    if mode == "mosaic":
        block = max(4, int(7 * scale))
        small = sub.scaled(
            max(1, rd.width() // block),
            max(1, rd.height() // block),
            Qt.IgnoreAspectRatio,
            Qt.FastTransformation,
        )
        back = small.scaled(rd.size(), Qt.IgnoreAspectRatio, Qt.FastTransformation)
    else:
        small_w = max(1, rd.width() // 10)
        small_h = max(1, rd.height() // 10)
        back = sub
        for _ in range(3):
            back = back.scaled(
                small_w, small_h, Qt.IgnoreAspectRatio, Qt.SmoothTransformation
            ).scaled(rd.size(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    painter = QPainter(image)
    painter.setClipPath(dev_path, Qt.IntersectClip)
    painter.drawImage(rd, back)
    painter.end()


def render_annotations(
    image: QImage, items: list[Shape], origin: QPointF, scale: float
) -> QImage:
    """把标注渲染到最终图片上（坐标为逻辑像素）。"""
    p = QPainter(image)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.TextAntialiasing, True)
    for s in items:
        if s.kind in EFFECT_TOOLS:
            p.end()
            apply_effect(image, s, origin, scale, s.kind)
            p = QPainter(image)
            p.setRenderHint(QPainter.Antialiasing, True)
        else:
            p.save()
            p.scale(scale, scale)
            p.translate(-origin.x(), -origin.y())
            draw_shape(p, s)
            p.restore()
    p.end()
    return image