"""PicPin 启动入口。

用法:
    python main.py            启动（后台托盘）
    python main.py --snip     启动并立即截图
    python main.py --pin      启动并把剪贴板内容贴图
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 必须在创建 QApplication 之前设置 DPI 感知，保证截图是物理像素
from snipcopy.winapi import set_dpi_awareness

set_dpi_awareness()

from snipcopy.app import run  # noqa: E402

if __name__ == "__main__":
    sys.exit(run())