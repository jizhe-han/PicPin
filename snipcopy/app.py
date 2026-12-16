"""应用入口逻辑：托盘、热键、截图流程、贴图、历史与设置。"""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QObject, QPoint, QRect, Qt, QTimer
from PySide6.QtGui import QCursor, QGuiApplication, QImage
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QSystemTrayIcon,
    QTextEdit,
    QVBoxLayout,
)

from . import icons, ui, winapi
from .config import APP_NAME, APP_VERSION, CONFIG, app_dir, history_dir
from .files import copy_image_to_clipboard, render_text_image, save_image_dialog
from .history import HistoryDialog, HistoryManager
from .hotkeys import HotkeyManager
from .ocr import run_ocr
from .overlay import Overlay
from .pin import PinManager
from .screen import capture_screens

HOTKEY_SNIP = 1
HOTKEY_PIN = 2
HOTKEY_PASSTHROUGH = 3
HOTKEY_RESTORE = 4


class TrayApp(QObject):
    def __init__(self, app: QApplication):
        super().__init__()
        self.app = app
        self.overlay: Overlay | None = None
        self.pin_manager = PinManager()
        self.history = HistoryManager()
        self.settings_dialog: QDialog | None = None
        self._history_dialog: HistoryDialog | None = None

        self.tray = QSystemTrayIcon(icons.tray_icon(), self)
        self.tray.setToolTip(f"{APP_NAME} {APP_VERSION}")
        self._build_menu()
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

        self.hotkeys = HotkeyManager(app, self._on_hotkey)
        self.apply_hotkeys()
        self.apply_startup()

        QTimer.singleShot(500, self.pin_manager.load_session)
        if CONFIG["first_run"]:
            CONFIG["first_run"] = False
            CONFIG.save()
            QTimer.singleShot(
                800,
                lambda: self.tray.showMessage(
                    APP_NAME,
                    f"{CONFIG['hotkey_snip']} 截图标注，{CONFIG['hotkey_pin']} 把剪贴板内容贴到屏幕上。\n"
                    "右键托盘图标可打开菜单。",
                    QSystemTrayIcon.Information,
                    5000,
                ),
            )

    # ---------- 菜单 ----------
    def _build_menu(self) -> None:
        menu = QMenu()
        menu.addAction(f"截图  ({CONFIG['hotkey_snip']})", self.start_snip)
        menu.addAction(f"粘贴为贴图  ({CONFIG['hotkey_pin']})", self.paste_pin)
        menu.addSeparator()
        menu.addAction("截图历史…", self.open_history)
        menu.addAction("设置…", self.open_settings)
        menu.addSeparator()
        menu.addAction("隐藏所有贴图", self.pin_manager.hide_all)
        menu.addAction("显示所有贴图", self.pin_manager.show_all)
        menu.addAction(
            f"恢复贴图的鼠标交互  ({CONFIG['hotkey_restore']})", self._restore_mouse
        )
        menu.addSeparator()
        menu.addAction("关于", self.show_about)
        menu.addAction("退出", self.quit)
        self.menu = menu
        self.tray.setContextMenu(menu)

    def _on_tray_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.start_snip()

    def _on_hotkey(self, hotkey_id: int) -> None:
        if hotkey_id == HOTKEY_SNIP:
            self.start_snip()
        elif hotkey_id == HOTKEY_PIN:
            self.paste_pin()
        elif hotkey_id == HOTKEY_PASSTHROUGH:
            self.toggle_pass_through()
        elif hotkey_id == HOTKEY_RESTORE:
            self._restore_mouse()

    def _bind_with_fallback(
        self,
        hotkey_id: int,
        key: str,
        fallbacks: tuple[str, ...],
        changed: list[tuple[str, str]],
    ) -> None:
        value = str(CONFIG[key])
        if self.hotkeys.bind(hotkey_id, value):
            return
        for alt in fallbacks:
            if alt == value:
                continue
            if self.hotkeys.bind(hotkey_id, alt):
                CONFIG[key] = alt
                changed.append((value, alt))
                return

    def apply_hotkeys(self) -> None:
        changed: list[tuple[str, str]] = []
        self._bind_with_fallback(
            HOTKEY_SNIP, "hotkey_snip",
            ("Ctrl+Alt+A", "Ctrl+Shift+A", "Ctrl+F1", "PrintScreen"), changed,
        )
        self._bind_with_fallback(
            HOTKEY_PIN, "hotkey_pin",
            ("Ctrl+Alt+P", "Ctrl+Alt+V", "Ctrl+F3"), changed,
        )
        self._bind_with_fallback(
            HOTKEY_PASSTHROUGH, "hotkey_passthrough",
            ("Ctrl+Alt+T", "Ctrl+Shift+T", "Ctrl+F9"), changed,
        )
        self._bind_with_fallback(
            HOTKEY_RESTORE, "hotkey_restore",
            ("Ctrl+Alt+R", "Ctrl+Shift+R", "Ctrl+F10"), changed,
        )
        if changed:
            CONFIG.save()
            detail = "；".join(f"{a} 已被占用，改用 {b}" for a, b in changed)
            self.tray.showMessage(
                APP_NAME, detail + "（可在设置中修改）", QSystemTrayIcon.Information, 5000
            )
        self.update_menu_labels()

    def update_menu_labels(self) -> None:
        actions = self.menu.actions()
        if len(actions) >= 2:
            actions[0].setText(f"截图  ({CONFIG['hotkey_snip']})")
            actions[1].setText(f"粘贴为贴图  ({CONFIG['hotkey_pin']})")
        for action in actions:
            if action.text().startswith("恢复贴图的鼠标交互"):
                action.setText(
                    f"恢复贴图的鼠标交互  ({CONFIG['hotkey_restore']})"
                )

    def toggle_pass_through(self) -> None:
        pin = self.pin_manager.pin_at(QCursor.pos())
        if pin is None:
            self.tray.showMessage(
                APP_NAME, "鼠标下没有贴图", QSystemTrayIcon.Information, 1800
            )
            return
        pin.set_pass_through(not pin.pass_through)
        state = "开启" if pin.pass_through else "关闭"
        self.tray.showMessage(
            APP_NAME,
            f"已{state}鼠标穿透（{CONFIG['hotkey_passthrough']}）",
            QSystemTrayIcon.Information,
            1500,
        )

    def apply_startup(self) -> None:
        command = self._startup_command()
        winapi.open_startup(bool(CONFIG["start_on_boot"]), command)

    def _startup_command(self) -> str:
        if getattr(sys, "frozen", False):
            return f'"{sys.executable}"'
        pythonw = Path(sys.executable).with_name("pythonw.exe")
        exe = pythonw if pythonw.exists() else Path(sys.executable)
        return f'"{exe}" "{app_dir() / "main.py"}"'

    # ---------- 截图 ----------
    def start_snip(self) -> None:
        if self.overlay is not None:
            try:
                self.overlay.close()
            except Exception:
                pass
            self.overlay = None
        QApplication.processEvents()

        shots = capture_screens()
        if not shots:
            self.tray.showMessage(APP_NAME, "屏幕捕获失败", QSystemTrayIcon.Warning, 2500)
            return
        ov = Overlay(shots)
        self.overlay = ov
        ov.finished.connect(self._on_snip_finished)
        ov.destroyed.connect(self._on_overlay_destroyed)
        ov.color_copied.connect(self._on_color_copied)
        ov.show()

    def _on_overlay_destroyed(self, *_args) -> None:
        self.overlay = None

    def _on_color_copied(self, value: str) -> None:
        self.tray.showMessage(APP_NAME, f"已复制颜色 {value}", QSystemTrayIcon.Information, 1200)

    def _on_snip_finished(self, image: QImage, action: str) -> None:
        center: QPoint | None = None
        if self.overlay is not None:
            region = getattr(self.overlay, "snip_region_global", None)
            if isinstance(region, QRect) and not region.isNull():
                center = region.center()

        if action == "copy":
            copy_image_to_clipboard(image)
            self._save_history(image)
            self._play_sound()
        elif action == "save":
            path = save_image_dialog(None, image)
            if path:
                self._save_history(image)
                self._play_sound()
                self.tray.showMessage(APP_NAME, f"已保存: {path}", QSystemTrayIcon.Information, 2000)
        elif action == "pin":
            if center is None:
                center = QCursor.pos()
            self.pin_manager.create_pin(image, center)
            self._save_history(image)
            self._play_sound()
        elif action == "ocr":
            run_ocr(image, self._on_ocr_done)
        self.overlay = None

    def _on_ocr_done(self, text: str, error: str) -> None:
        if error:
            QMessageBox.information(None, "文字识别", f"识别失败：{error}")
            return
        if not text:
            QMessageBox.information(None, "文字识别", "未识别到文字。")
            return
        QGuiApplication.clipboard().setText(text)
        dlg = QDialog(None)
        dlg.setWindowTitle("识别结果")
        dlg.resize(640, 460)
        dlg.setStyleSheet(
            ui.dialog_qss()
            + "QTextEdit { background:#FFFFFF; color:#101828;"
            " border:1px solid #D0D5DD; border-radius:6px; padding:8px;"
            " selection-background-color:#DCE9F5; selection-color:#101828; }"
        )
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(22, 18, 22, 16)
        lay.setSpacing(8)
        title = QLabel("识别结果")
        title.setObjectName("title")
        subtitle = QLabel("已复制到剪贴板，可直接粘贴")
        subtitle.setObjectName("subtitle")
        lay.addWidget(title)
        lay.addWidget(subtitle)
        box = QTextEdit(dlg)
        box.setPlainText(text)
        lay.addWidget(box, 1)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addStretch(1)
        copy_btn = QPushButton("复制", dlg)
        copy_btn.setObjectName("primary")
        copy_btn.clicked.connect(lambda: QGuiApplication.clipboard().setText(text))
        close_btn = QPushButton("关闭", dlg)
        close_btn.clicked.connect(dlg.accept)
        row.addWidget(copy_btn)
        row.addWidget(close_btn)
        lay.addLayout(row)
        dlg.exec()

    def _save_history(self, image: QImage) -> None:
        if CONFIG["auto_save_history"]:
            try:
                self.history.add(image)
            except Exception:
                pass

    def _play_sound(self) -> None:
        if not CONFIG["play_sound"]:
            return
        try:
            import winsound

            winsound.PlaySound(
                "SystemAsterisk", winsound.SND_ALIAS | winsound.SND_ASYNC
            )
        except Exception:
            QApplication.beep()

    # ---------- 贴图 ----------
    def paste_pin(self) -> None:
        clipboard = QGuiApplication.clipboard()
        mime = clipboard.mimeData()
        image = QImage()
        if mime is not None:
            if mime.hasImage():
                image = QImage(clipboard.image())
            elif mime.hasUrls():
                for url in mime.urls():
                    if url.isLocalFile():
                        candidate = QImage(url.toLocalFile())
                        if not candidate.isNull():
                            image = candidate
                            break
            if image.isNull() and mime.hasText():
                text = mime.text()
                if text.strip():
                    image = render_text_image(text)
        if image.isNull():
            self.tray.showMessage(
                APP_NAME, "剪贴板中没有图片或文字", QSystemTrayIcon.Information, 2000
            )
            return
        self.pin_manager.create_pin(image, QCursor.pos())
        self._play_sound()

    # ---------- 对话框 ----------
    def open_history(self) -> None:
        if self._history_dialog is None:
            self._history_dialog = HistoryDialog(self.history)
            self._history_dialog.pinRequested.connect(self._pin_file)
            self._history_dialog.finished.connect(self._on_history_closed)
        self._history_dialog.reload()
        self._history_dialog.show()
        self._history_dialog.raise_()
        self._history_dialog.activateWindow()

    def _on_history_closed(self, *_args) -> None:
        self._history_dialog = None

    def _pin_file(self, path: str) -> None:
        image = QImage(path)
        if not image.isNull():
            self.pin_manager.create_pin(image, QCursor.pos())

    def open_settings(self) -> None:
        from .settings_ui import SettingsDialog

        if self.settings_dialog is not None:
            return
        dlg = SettingsDialog(None)
        self.settings_dialog = dlg
        if dlg.exec():
            self.apply_hotkeys()
            self.apply_startup()
        self.settings_dialog = None

    def _restore_mouse(self) -> None:
        count = self.pin_manager.restore_mouse()
        self.tray.showMessage(
            APP_NAME,
            f"已恢复 {count} 张贴图的鼠标交互（{CONFIG['hotkey_restore']}）",
            QSystemTrayIcon.Information,
            1500,
        )

    def show_about(self) -> None:
        QMessageBox.about(
            None,
            f"关于 {APP_NAME}",
            f"<b>{APP_NAME} {APP_VERSION}</b><br><br>"
            "一个用 Python + Qt 实现的截图 / 贴图工具。<br><br>"
            "<b>快捷键</b><br>"
            f"{CONFIG['hotkey_snip']} 截图与标注<br>"
            f"{CONFIG['hotkey_pin']} 剪贴板内容贴图<br>"
            f"{CONFIG['hotkey_passthrough']} 切换鼠标下贴图的穿透<br>"
            f"{CONFIG['hotkey_restore']} 恢复所有贴图的鼠标交互<br><br>"
            "<b>截图界面</b><br>"
            "Enter / F2 / 双击：复制　Ctrl+S：保存　Ctrl+T：贴图<br>"
            "R 矩形　E 椭圆　A 箭头　L 直线　P 画笔　H 荧光笔<br>"
            "T 文字（多行，Ctrl+Enter 确认）　N 序号　M 马赛克　B 模糊<br>"
            "V 编辑标注（选中后可拖动/缩放，Delete 删除）　X 橡皮<br>"
            "C 复制光标颜色　Ctrl+Z / Ctrl+Y：撤销 / 重做　Esc：取消<br><br>"
            "<b>贴图</b><br>"
            "拖动边缘/角可缩放；滚轮缩放；Ctrl+滚轮透明度；"
            "右键拖动旋转；双击关闭<br><br>"
            f"历史目录：{history_dir()}",
        )

    # ---------- 退出 ----------
    def quit(self) -> None:
        try:
            self.pin_manager.save_session()
            self.pin_manager.close_all()
            self.hotkeys.unbind_all()
            if self.overlay is not None:
                self.overlay.close()
            self.tray.hide()
        finally:
            self.app.quit()


def run(argv: list[str] | None = None) -> int:
    from PySide6.QtNetwork import QLocalServer, QLocalSocket

    argv = list(argv or sys.argv)
    app = QApplication(argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setStyle("Fusion")
    ui.apply_palette(app)
    app.setWindowIcon(icons.tray_icon())

    if not QSystemTrayIcon.isSystemTrayAvailable():
        QMessageBox.critical(None, APP_NAME, "当前系统不支持托盘图标，程序无法运行。")
        return 1

    server_name = "PicPin-IPC"
    if not winapi.acquire_single_instance():
        socket = QLocalSocket()
        socket.connectToServer(server_name)
        if socket.waitForConnected(800):
            action = "quit" if "--quit" in argv else ("pin" if "--pin" in argv else "snip")
            socket.write(action.encode("utf-8"))
            socket.flush()
            socket.waitForBytesWritten(300)
            socket.disconnectFromServer()
        return 0

    server = QLocalServer()
    if not server.listen(server_name):
        QLocalServer.removeServer(server_name)
        server.listen(server_name)

    tray_app = TrayApp(app)

    def on_new_connection() -> None:
        conn = server.nextPendingConnection()
        if conn is None:
            return
        conn.waitForReadyRead(300)
        data = bytes(conn.readAll()).decode("utf-8", errors="ignore")
        if "quit" in data:
            QTimer.singleShot(30, tray_app.quit)
        elif "pin" in data:
            QTimer.singleShot(30, tray_app.paste_pin)
        elif "snip" in data:
            QTimer.singleShot(30, tray_app.start_snip)
        conn.disconnectFromServer()

    server.newConnection.connect(on_new_connection)

    if "--pin" in argv:
        QTimer.singleShot(600, tray_app.paste_pin)
    elif "--snip" in argv:
        QTimer.singleShot(600, tray_app.start_snip)

    return app.exec()