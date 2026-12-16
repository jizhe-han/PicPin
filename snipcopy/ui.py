"""界面样式：低饱和、卡片化的浅色学术风。"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPalette, QPen

from . import theme


def ui_accent() -> QColor:
    """把主题色压进低饱和、深蓝灰区间，得到适合界面的学术色。"""
    color = QColor(theme.accent_color())
    h, s, l, a = color.getHsl()
    if s > 0:
        s = max(90, min(s, 140))
        l = max(80, min(l, 110))
        color.setHsl(h, s, l)
    return color


def _check_icon_path() -> str:
    """生成勾选框的对勾图标（首次写入用户目录后复用）。"""
    from .config import data_dir

    path = data_dir() / "ui" / "check.png"
    if path.exists():
        return path.as_posix()
    img = QImage(28, 28, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    pen = QPen(QColor("#FFFFFF"), 3.4)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    tick = QPainterPath()
    tick.moveTo(7.0, 14.6)
    tick.lineTo(12.0, 19.6)
    tick.lineTo(21.2, 8.6)
    p.drawPath(tick)
    p.end()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        img.save(str(path), "PNG")
    except Exception:
        return ""
    return path.as_posix()


def apply_palette(app) -> None:
    """统一非 QSS 控件（勾选框、滚动条等）的配色。"""
    accent = ui_accent()
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor("#F5F6F8"))
    palette.setColor(QPalette.WindowText, QColor("#344054"))
    palette.setColor(QPalette.Base, QColor("#FFFFFF"))
    palette.setColor(QPalette.AlternateBase, QColor("#F5F6F8"))
    palette.setColor(QPalette.Text, QColor("#101828"))
    palette.setColor(QPalette.Button, QColor("#FFFFFF"))
    palette.setColor(QPalette.ButtonText, QColor("#344054"))
    palette.setColor(QPalette.Highlight, accent)
    palette.setColor(QPalette.HighlightedText, QColor("#FFFFFF"))
    palette.setColor(QPalette.PlaceholderText, QColor("#98A2B3"))
    palette.setColor(QPalette.ToolTipBase, QColor("#1F2937"))
    palette.setColor(QPalette.ToolTipText, QColor("#FFFFFF"))
    palette.setColor(QPalette.Link, accent)
    app.setPalette(palette)


def dialog_qss() -> str:
    accent = ui_accent().name()
    accent_hover = ui_accent().darker(112).name()
    check = _check_icon_path()
    check_rule = (
        f"image: url({check});" if check else ""
    )
    return f"""
    QDialog {{
        background: #F5F6F8;
        font-family: "Microsoft YaHei UI", "Segoe UI";
        font-size: 13px;
    }}
    QWidget#page {{ background: transparent; }}
    QLabel {{ color: #344054; }}
    QLabel#title {{ font-size: 20px; font-weight: 600; color: #101828; }}
    QLabel#subtitle {{ font-size: 12px; color: #667085; }}
    QLabel#hint {{ font-size: 12px; color: #667085; }}
    QGroupBox {{
        background: #FFFFFF;
        border: 1px solid #E4E7EC;
        border-radius: 8px;
        margin-top: 28px;
        padding: 16px 18px 16px 18px;
        font-weight: 600;
        color: #1D2939;
    }}
    QGroupBox::title {{
        subcontrol-origin: margin;
        subcontrol-position: top left;
        left: 2px;
        top: 2px;
        padding: 0;
        background: transparent;
        color: #101828;
        font-size: 13px;
    }}
    QLineEdit, QComboBox, QSpinBox {{
        background: #FFFFFF;
        color: #101828;
        border: 1px solid #D0D5DD;
        border-radius: 6px;
        padding: 5px 8px;
        min-height: 20px;
        selection-background-color: {accent};
        selection-color: #FFFFFF;
    }}
    QLineEdit:focus, QComboBox:focus, QSpinBox:focus {{
        border: 1px solid {accent};
    }}
    QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled {{
        background: #F2F4F7;
        color: #98A2B3;
    }}
    QKeySequenceEdit {{
        background: transparent;
        border: none;
        padding: 0;
    }}
    QKeySequenceEdit QLineEdit {{
        background: #FFFFFF;
        color: #101828;
        border: 1px solid #D0D5DD;
        border-radius: 6px;
        padding: 5px 8px;
        min-height: 20px;
    }}
    QKeySequenceEdit QLineEdit:focus {{
        border: 1px solid {accent};
    }}
    QComboBox::drop-down {{
        border: none;
        width: 22px;
        background: transparent;
    }}

    QComboBox QAbstractItemView {{
        background: #FFFFFF;
        color: #101828;
        border: 1px solid #D0D5DD;
        border-radius: 6px;
        padding: 4px;
        selection-background-color: #EEF4FB;
        selection-color: #1D4F7A;
        outline: 0;
    }}
    QPushButton {{
        background: #FFFFFF;
        color: #344054;
        border: 1px solid #D0D5DD;
        border-radius: 6px;
        padding: 6px 16px;
        min-height: 22px;
    }}
    QPushButton:hover {{ background: #F9FAFB; border-color: #98A2B3; }}
    QPushButton:pressed {{ background: #F2F4F7; }}
    QPushButton:disabled {{ color: #98A2B3; background: #F2F4F7; }}
    QPushButton#primary {{
        background: {accent};
        border: 1px solid {accent};
        color: #FFFFFF;
        font-weight: 600;
    }}
    QPushButton#primary:hover {{
        background: {accent_hover};
        border-color: {accent_hover};
    }}
    QPushButton#danger {{ color: #B42318; }}
    QCheckBox {{ color: #344054; spacing: 8px; }}
    QCheckBox::indicator {{
        width: 15px;
        height: 15px;
        border: 1px solid #D0D5DD;
        border-radius: 3px;
        background: #FFFFFF;
    }}
    QCheckBox::indicator:hover {{ border-color: #98A2B3; }}
    QCheckBox::indicator:checked {{
        background: {accent};
        border-color: {accent};
        {check_rule}
    }}
    QCheckBox::indicator:checked:hover {{
        background: {accent_hover};
        border-color: {accent_hover};
    }}
    QScrollArea {{ border: none; background: transparent; }}
    QScrollArea > QWidget > QWidget {{ background: transparent; }}
    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
    QScrollBar::handle:vertical {{
        background: #D0D5DD; border-radius: 5px; min-height: 30px;
    }}
    QScrollBar::handle:vertical:hover {{ background: #98A2B3; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: none; }}
    QToolTip {{
        background: #1F2937; color: #FFFFFF; border: none; padding: 4px 8px;
    }}
    """


def thumb_qss() -> str:
    accent = ui_accent().name()
    return f"""
    QToolButton {{
        color: #475467;
        border: 1px solid #E4E7EC;
        border-radius: 8px;
        padding: 6px;
        background: #FFFFFF;
    }}
    QToolButton:hover {{
        background: #FFFFFF;
        border-color: #98A2B3;
    }}
    QToolButton:pressed {{ background: #F2F4F7; }}
    QToolButton:checked {{ border-color: {accent}; }}
    """


def menu_qss() -> str:
    accent = ui_accent().name()
    return f"""
    QMenu {{
        background: #FFFFFF;
        color: #344054;
        border: 1px solid #D0D5DD;
        border-radius: 6px;
        padding: 4px;
    }}
    QMenu::item {{
        padding: 7px 22px;
        border-radius: 4px;
        margin: 1px 4px;
    }}
    QMenu::item:selected {{
        background: #EEF4FB;
        color: #1D4F7A;
    }}
    QMenu::item:disabled {{ color: #98A2B3; }}
    QMenu::separator {{
        height: 1px;
        background: #E4E7EC;
        margin: 4px 8px;
    }}
    QMenu::icon {{ left: 8px; }}
    """


def menu_accent() -> str:
    return ui_accent().name()
