@echo off
rem 打包为独立 Windows 程序（需要网络安装 pyinstaller；OCR 需要已安装 rapidocr）
cd /d "%~dp0"
python -m pip install pyinstaller
if errorlevel 1 goto :eof

python -m PyInstaller --noconfirm --clean --windowed --onedir --name PicPin ^
  --icon picpin.ico --collect-all rapidocr main.py
if errorlevel 1 goto :eof

echo.
echo 构建完成：dist\PicPin\PicPin.exe
echo 整个 dist\PicPin 文件夹可直接拷贝运行。
echo.
pause