"""设置对话框。"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QIcon, QKeySequence, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from . import theme, ui, winapi
from .config import APP_NAME, CONFIG, out_save_dir


class SettingsDialog(QDialog):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} 设置")
        self.setStyleSheet(ui.dialog_qss())
        self.resize(680, 820)
        self.setMinimumSize(560, 560)

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 16)
        root.setSpacing(12)

        title = QLabel("设置")
        title.setObjectName("title")
        subtitle = QLabel("截图、贴图与界面偏好")
        subtitle.setObjectName("subtitle")
        root.addWidget(title)
        root.addWidget(subtitle)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        container = QWidget()
        container.setObjectName("page")
        lay = QVBoxLayout(container)
        lay.setContentsMargins(0, 6, 0, 6)
        lay.setSpacing(4)
        scroll.setWidget(container)
        root.addWidget(scroll, 1)

        box_keys = QGroupBox("快捷键", container)
        form_keys = QFormLayout(box_keys)
        form_keys.setContentsMargins(0, 2, 0, 0)
        form_keys.setVerticalSpacing(10)
        form_keys.setHorizontalSpacing(16)
        form_keys.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form_keys.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.hotkey_snip = QKeySequenceEdit(QKeySequence(str(CONFIG["hotkey_snip"])))
        self.hotkey_pin = QKeySequenceEdit(QKeySequence(str(CONFIG["hotkey_pin"])))
        self.hotkey_pass = QKeySequenceEdit(
            QKeySequence(str(CONFIG["hotkey_passthrough"]))
        )
        self.hotkey_restore = QKeySequenceEdit(
            QKeySequence(str(CONFIG["hotkey_restore"]))
        )
        form_keys.addRow("截图 / 标注：", self.hotkey_snip)
        form_keys.addRow("粘贴为贴图：", self.hotkey_pin)
        form_keys.addRow("鼠标穿透：", self.hotkey_pass)
        form_keys.addRow("恢复鼠标交互：", self.hotkey_restore)
        lay.addWidget(box_keys)

        box_behavior = QGroupBox("行为", container)
        form_b = QFormLayout(box_behavior)
        form_b.setContentsMargins(0, 2, 0, 0)
        form_b.setVerticalSpacing(10)
        form_b.setHorizontalSpacing(16)
        form_b.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form_b.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.chk_sound = QCheckBox("截图后播放提示音")
        self.chk_sound.setChecked(bool(CONFIG["play_sound"]))
        self.chk_magnifier = QCheckBox("显示放大镜")
        self.chk_magnifier.setChecked(bool(CONFIG["show_magnifier"]))
        self.chk_color = QCheckBox("显示光标处颜色值")
        self.chk_color.setChecked(bool(CONFIG["show_color"]))
        self.chk_history = QCheckBox("复制 / 贴图时自动保存到历史")
        self.chk_history.setChecked(bool(CONFIG["auto_save_history"]))
        self.chk_restore = QCheckBox("启动时恢复上次的贴图")
        self.chk_restore.setChecked(bool(CONFIG["restore_pins"]))
        self.chk_startup = QCheckBox("开机自动启动")
        self.chk_startup.setChecked(bool(CONFIG["start_on_boot"]))
        for w in (
            self.chk_sound, self.chk_magnifier, self.chk_color,
            self.chk_history, self.chk_restore, self.chk_startup,
        ):
            form_b.addRow(w)
        self.zoom_combo = QComboBox()
        for z in (4, 6, 8, 10, 12):
            self.zoom_combo.addItem(f"{z}×", z)
        idx = self.zoom_combo.findData(int(CONFIG["magnifier_zoom"]))
        self.zoom_combo.setCurrentIndex(idx if idx >= 0 else 2)
        form_b.addRow("放大镜倍率：", self.zoom_combo)
        lay.addWidget(box_behavior)

        box_ui = QGroupBox("界面", container)
        form_ui = QFormLayout(box_ui)
        form_ui.setContentsMargins(0, 2, 0, 0)
        form_ui.setVerticalSpacing(10)
        form_ui.setHorizontalSpacing(16)
        form_ui.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form_ui.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.chk_two_rows = QCheckBox("截图工具栏分两行显示")
        self.chk_two_rows.setChecked(bool(CONFIG["toolbar_two_rows"]))
        form_ui.addRow(self.chk_two_rows)

        self.theme_combo = QComboBox()
        self.theme_combo.addItem("跟随系统", "system")
        self.theme_combo.addItem("自定义颜色", "custom")
        theme_value = str(CONFIG["theme_color"] or "system")
        custom = theme_value.lower() != "system"
        picked = QColor(theme_value if custom else theme.accent_color().name())
        self._theme_color = picked if picked.isValid() else theme.accent_color()
        self.theme_combo.setCurrentIndex(1 if custom else 0)
        self.theme_btn = QPushButton()
        self.theme_btn.clicked.connect(self._pick_theme)
        self.theme_combo.currentIndexChanged.connect(
            lambda _idx: self._update_theme_btn()
        )
        theme_row = QHBoxLayout()
        theme_row.addWidget(self.theme_combo, 1)
        theme_row.addWidget(self.theme_btn)
        theme_wrap = QWidget()
        theme_wrap.setLayout(theme_row)
        form_ui.addRow("主题色：", theme_wrap)
        hint = QLabel("主题色在下次截图 / 新建贴图时生效")
        hint.setObjectName("hint")
        form_ui.addRow(hint)
        self._update_theme_btn()
        lay.addWidget(box_ui)

        box_save = QGroupBox("保存", container)
        form_s = QFormLayout(box_save)
        form_s.setContentsMargins(0, 2, 0, 0)
        form_s.setVerticalSpacing(10)
        form_s.setHorizontalSpacing(16)
        form_s.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form_s.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.dir_edit = QLineEdit()
        self.dir_edit.setPlaceholderText(str(out_save_dir()))
        if CONFIG["save_dir"]:
            self.dir_edit.setText(str(CONFIG["save_dir"]))
        browse = QPushButton("浏览…")
        browse.clicked.connect(self._browse)
        row = QHBoxLayout()
        row.addWidget(self.dir_edit, 1)
        row.addWidget(browse)
        wrap = QWidget()
        wrap.setLayout(row)
        form_s.addRow("默认目录：", wrap)
        self.format_combo = QComboBox()
        for label, value in (("PNG（无损）", "png"), ("JPEG", "jpg"), ("WebP", "webp")):
            self.format_combo.addItem(label, value)
        idx = self.format_combo.findData(str(CONFIG["image_format"]))
        self.format_combo.setCurrentIndex(idx if idx >= 0 else 0)
        form_s.addRow("默认格式：", self.format_combo)
        self.quality_spin = QSpinBox()
        self.quality_spin.setRange(60, 100)
        self.quality_spin.setValue(int(CONFIG["jpeg_quality"]))
        form_s.addRow("JPEG 质量：", self.quality_spin)
        save_hint = QLabel("另存为对话框会默认停在上次保存的目录")
        save_hint.setObjectName("hint")
        form_s.addRow(save_hint)
        lay.addWidget(box_save)

        tip = QLabel("截图界面：Enter / F2 复制、Ctrl+S 保存、Ctrl+T 贴图、C 复制颜色、Esc 取消。")
        tip.setWordWrap(True)
        tip.setObjectName("hint")
        lay.addWidget(tip)

        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel, parent=self
        )
        ok_btn = buttons.button(QDialogButtonBox.Ok)
        ok_btn.setText("保存")
        ok_btn.setMinimumWidth(88)
        accent = ui.ui_accent()
        ok_btn.setStyleSheet(
            f"QPushButton {{ background:{accent.name()}; color:#FFFFFF;"
            f" border:1px solid {accent.name()}; border-radius:6px;"
            f" font-weight:600; padding:6px 20px; }}"
            f"QPushButton:hover {{ background:{accent.darker(112).name()};"
            f" border-color:{accent.darker(112).name()}; }}"
        )
        buttons.button(QDialogButtonBox.Cancel).setText("取消")
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _browse(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "选择默认保存目录", str(out_save_dir()))
        if path:
            self.dir_edit.setText(path)

    def _update_theme_btn(self) -> None:
        custom = self.theme_combo.currentData() == "custom"
        self.theme_btn.setEnabled(custom)
        pm = QPixmap(16, 16)
        pm.fill(self._theme_color)
        self.theme_btn.setIcon(QIcon(pm))
        self.theme_btn.setIconSize(QSize(14, 14))
        self.theme_btn.setText(
            f" {self._theme_color.name().upper()}" if custom else "跟随系统"
        )

    def _pick_theme(self) -> None:
        color = QColorDialog.getColor(self._theme_color, self, "选择主题色")
        if color.isValid():
            self._theme_color = color
            idx = self.theme_combo.findData("custom")
            if idx >= 0:
                self.theme_combo.setCurrentIndex(idx)
            self._update_theme_btn()

    def _accept(self) -> None:
        snip = self.hotkey_snip.keySequence().toString(QKeySequence.PortableText)
        pin = self.hotkey_pin.keySequence().toString(QKeySequence.PortableText)
        passthrough = self.hotkey_pass.keySequence().toString(QKeySequence.PortableText)
        restore = self.hotkey_restore.keySequence().toString(QKeySequence.PortableText)
        values = [
            ("截图 / 标注", snip),
            ("粘贴为贴图", pin),
            ("鼠标穿透", passthrough),
            ("恢复鼠标交互", restore),
        ]
        for label, value in values:
            if not value:
                QMessageBox.warning(self, "快捷键", f"“{label}”快捷键不能为空。")
                return
            if not winapi.parse_hotkey(value):
                QMessageBox.warning(self, "快捷键", f"无法识别快捷键：{value}")
                return
        if len({value for _label, value in values}) != len(values):
            QMessageBox.warning(self, "快捷键", "四个快捷键不能重复。")
            return

        CONFIG["hotkey_snip"] = snip
        CONFIG["hotkey_pin"] = pin
        CONFIG["hotkey_passthrough"] = passthrough
        CONFIG["hotkey_restore"] = restore
        CONFIG["play_sound"] = self.chk_sound.isChecked()
        CONFIG["show_magnifier"] = self.chk_magnifier.isChecked()
        CONFIG["show_color"] = self.chk_color.isChecked()
        CONFIG["auto_save_history"] = self.chk_history.isChecked()
        CONFIG["restore_pins"] = self.chk_restore.isChecked()
        CONFIG["start_on_boot"] = self.chk_startup.isChecked()
        CONFIG["toolbar_two_rows"] = self.chk_two_rows.isChecked()
        CONFIG["theme_color"] = (
            "system"
            if self.theme_combo.currentData() == "system"
            else self._theme_color.name()
        )
        CONFIG["magnifier_zoom"] = int(self.zoom_combo.currentData())
        new_dir = self.dir_edit.text().strip()
        if new_dir != str(CONFIG["save_dir"] or ""):
            # 改了默认目录后，不再沿用上一次另存为的目录
            CONFIG["last_save_dir"] = ""
        CONFIG["save_dir"] = new_dir
        CONFIG["image_format"] = self.format_combo.currentData()
        CONFIG["jpeg_quality"] = self.quality_spin.value()
        if CONFIG["save_dir"]:
            try:
                Path(CONFIG["save_dir"]).mkdir(parents=True, exist_ok=True)
            except Exception:
                CONFIG["save_dir"] = ""
        CONFIG.save()
        self.accept()