"""OCR 文字识别（基于已安装的 RapidOCR，可选）。"""
from __future__ import annotations

import os
import tempfile

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal
from PySide6.QtGui import QImage


class _OcrSignals(QObject):
    finished = Signal(str, str)  # (text, error)


class _OcrTask(QRunnable):
    def __init__(self, image: QImage):
        super().__init__()
        self.image = image
        self.signals = _OcrSignals()

    def run(self) -> None:
        path = ""
        try:
            fd, path = tempfile.mkstemp(suffix=".png", prefix="snipcopy_ocr_")
            os.close(fd)
            if not self.image.save(path, "PNG"):
                raise RuntimeError("图片保存失败")
            try:
                from rapidocr import RapidOCR
            except ImportError as e:
                raise RuntimeError("未安装 RapidOCR，请执行: pip install rapidocr") from e

            engine = RapidOCR()
            result = engine(path)
            texts = []
            txts = getattr(result, "txts", None)
            if txts:
                texts = [str(t) for t in txts if str(t).strip()]
            elif isinstance(result, (list, tuple)):
                for item in result:
                    if isinstance(item, (list, tuple)) and len(item) >= 2:
                        if isinstance(item[1], str):
                            texts.append(item[1])
            if not texts:
                self.signals.finished.emit("", "未识别到文字")
            else:
                self.signals.finished.emit("\n".join(texts), "")
        except Exception as e:  # 模型下载失败、环境异常等
            self.signals.finished.emit("", f"{e}")
        finally:
            if path:
                try:
                    os.remove(path)
                except OSError:
                    pass


def run_ocr(image: QImage, on_done) -> None:
    task = _OcrTask(image)
    task.signals.finished.connect(on_done)
    QThreadPool.globalInstance().start(task)