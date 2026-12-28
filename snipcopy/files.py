"""图片保存 / 剪贴板 / 文本贴图等公共工具。"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter
from PySide6.QtWidgets import QFileDialog, QWidget

from .config import APP_NAME, CONFIG, out_save_dir


def default_stem() -> str:
    return datetime.now().strftime(f"{APP_NAME}_%Y-%m-%d_%H-%M-%S")


def save_image(path: str, image: QImage) -> bool:
    ext = Path(path).suffix.lower().lstrip(".")
    try:
        if ext in ("jpg", "jpeg"):
            return image.save(path, "JPEG", int(CONFIG["jpeg_quality"]))
        if ext == "webp":
            return image.save(path, "WEBP", 92)
        return image.save(path, "PNG")
    except Exception:
        return False


def last_save_dir() -> Path:
    """上次成功保存所在目录，不可用时退回默认目录。"""
    last = str(CONFIG["last_save_dir"] or "").strip()
    if last:
        path = Path(last)
        if path.is_dir():
            return path
    return out_save_dir()


def save_image_dialog(parent: QWidget | None, image: QImage) -> str | None:
    ext = {"jpg": "jpg", "jpeg": "jpg", "webp": "webp"}.get(
        str(CONFIG["image_format"]).lower(), "png"
    )
    start = last_save_dir() / f"{default_stem()}.{ext}"
    path, _selected = QFileDialog.getSaveFileName(
        parent,
        "保存截图",
        str(start),
        "PNG 图片 (*.png);;JPEG 图片 (*.jpg);;WebP 图片 (*.webp)",
    )
    if not path:
        return None
    if not Path(path).suffix:
        path += f".{ext}"
    if save_image(path, image):
        CONFIG["last_save_dir"] = str(Path(path).resolve().parent)
        CONFIG.save()
    return path


def copy_image_to_clipboard(image: QImage) -> None:
    QGuiApplication.clipboard().setImage(image)


def render_text_image(text: str, max_width: int = 520) -> QImage:
    """把剪贴板文字渲染成一张贴图。"""
    font = QFont("Microsoft YaHei")
    font.setPixelSize(17)
    margin = 16

    from PySide6.QtGui import QFontMetrics

    fm = QFontMetrics(font)
    bound = fm.boundingRect(
        QRectF(0, 0, max_width - margin * 2, 10000).toRect(),
        Qt.TextWordWrap,
        text,
    )
    height = max(60, bound.height() + margin * 2)

    img = QImage(int(max_width * 2), int(height * 2), QImage.Format_ARGB32_Premultiplied)
    img.fill(QColor("#FFFFFF"))
    img.setDevicePixelRatio(2.0)
    painter = QPainter(img)
    painter.setRenderHint(QPainter.TextAntialiasing, True)
    painter.setFont(font)
    painter.setPen(QColor("#202020"))
    painter.drawText(
        QRectF(margin, margin, max_width - margin * 2, height - margin * 2),
        Qt.TextWordWrap | Qt.AlignLeft | Qt.AlignTop,
        text,
    )
    painter.end()
    return img