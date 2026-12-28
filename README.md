# PicPin（图钉）

[![Build Release](https://github.com/jizhe-han/PicPin/actions/workflows/build.yml/badge.svg)](https://github.com/jizhe-han/PicPin/actions/workflows/build.yml)
[![Release](https://img.shields.io/github/v/release/jizhe-han/PicPin?display_name=tag&sort=semver)](https://github.com/jizhe-han/PicPin/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11-0078D4)](#)

仓库地址：<https://github.com/jizhe-han/PicPin>

Windows 截图 / 标注 / 贴图工具，使用 Python + PySide6（Qt6）实现。支持多屏高 DPI、窗口检测、放大镜取色、标注编辑、贴图、OCR、历史记录与全局热键。

## 预览

![截图标注](docs/screenshots/annotate.webp)

| 贴图 | 设置 |
|---|---|
| ![贴图](docs/screenshots/pin.webp) | ![设置](docs/screenshots/settings.webp) |

## 下载

前往 [Releases](https://github.com/jizhe-han/PicPin/releases) 下载：

- `PicPin.exe`：单文件版，直接运行（首次启动会解压到临时目录）
- `PicPin-portable.zip`：目录版，解压后运行 `PicPin.exe`，启动更快

## 功能

- **截图**：F1 触发；拖拽选区、点击选窗口/控件、边缘吸附、Ctrl+A 全屏、放大镜显示坐标与颜色、按 `C` 复制颜色。
- **标注**：矩形、椭圆、箭头、直线、画笔、荧光笔、多行文字、自动序号、马赛克/模糊笔刷、橡皮擦，支持撤销重做。
- **标注编辑**：按 `V` 或工具栏“编辑标注”，可选中、拖动、缩放、删除已有标注。
- **贴图**：把剪贴板图片/文字或截图贴到屏幕上；拖动边缘/角缩放、滚轮缩放、右键拖拽任意角度旋转、透明度、翻转、鼠标穿透、分组、会话恢复。
- **保存**：另存为对话框默认停在上次保存的目录；可选 PNG / JPEG / WebP，JPEG 质量可调。
- **外观**：浅色学术风界面（卡片式分组、低饱和强调色）；工具栏可切换一行/两行；主题色可跟随 Windows 强调色或自定义。
- **OCR**：选中区域提取文字（基于 RapidOCR，打包版本内置模型）。
- **系统集成**：托盘菜单、自定义全局热键、开机启动、单实例、截图历史、设置、提示音。

## 快捷键

| 功能 | 快捷键 |
|---|---|
| 截图 / 标注 | `F1` |
| 剪贴板贴图 | `F3` |
| 鼠标穿透（鼠标下的贴图） | `Ctrl+Alt+T` |
| 恢复所有贴图的鼠标交互 | `Ctrl+Alt+R` |
| 复制并关闭 | `Enter` / `F2` / 双击选区 / `Ctrl+C` |
| 另存为 | `Ctrl+S` |
| 贴到屏幕 | `Ctrl+T` |
| 撤销 / 重做 | `Ctrl+Z` / `Ctrl+Y` |
| 编辑标注 / 矩形 / 椭圆 / 箭头 / 直线 | `V` / `R` / `E` / `A` / `L` |
| 画笔 / 荧光笔 / 文字 / 序号 | `P` / `H` / `T` / `N` |
| 马赛克 / 模糊 / 橡皮 | `M` / `B` / `X` |
| 删除选中标注 | `Delete` / `Backspace` |

热键被其他程序占用时会自动回退，并可在“设置”中修改。

## 运行

```bat
python -m pip install -r requirements.txt
python main.py
```

- `python main.py --snip`：启动并立即截图
- `python main.py --pin`：把剪贴板内容贴图
- `python main.py --quit`：退出已运行实例

也可以直接双击 `run.bat`。

## 打包

```bat
build.bat            :: 目录版 dist\PicPin\PicPin.exe
build-onefile.bat    :: 单文件版 dist\PicPin.exe
```

需要安装 PyInstaller；OCR 依赖通过 `--collect-all rapidocr` 一并打入。

## 自动构建

推送 `v*` 标签会触发 [.github/workflows/build.yml](.github/workflows/build.yml)，自动构建目录版与单文件版并创建 GitHub Release：

```bat
git tag v1.0.0
git push origin v1.0.0
```

也可以在 GitHub Actions 页面手动运行工作流，仅上传构建产物、不创建 Release。

## 项目结构

```
main.py                 启动入口
snipcopy/
  app.py                托盘、热键、截图流程
  overlay.py            截图选区、工具栏、标注交互
  items.py              标注图形与渲染
  pin.py                贴图窗口
  history.py            截图历史
  settings_ui.py        设置界面
  ui.py                 界面样式（浅色学术风）
  ocr.py                OCR
  theme.py              主题色
  winapi.py             Win32 封装（热键、窗口检测）
  files.py              保存 / 剪贴板 / 文本贴图
  icons.py              动态绘制图标
  config.py             配置与路径
docs/screenshots/       预览截图
.github/workflows/      GitHub Actions
build.bat               目录版打包
build-onefile.bat       单文件版打包
picpin.ico              应用图标
```

配置、历史与贴图会话保存在 `%APPDATA%\PicPin`。

## 环境

- Windows 10/11
- Python 3.10+（开发使用 3.14，CI 使用 3.12）
- PySide6-Essentials
- RapidOCR + ONNX Runtime（OCR 功能需要）

## License

[MIT](LICENSE)