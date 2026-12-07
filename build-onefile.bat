@echo off
rem 构建单文件 exe（体积较大，首次启动会解压到临时目录）
cd /d "%~dp0"
python -m pip install pyinstaller
if errorlevel 1 goto :eof

python -m PyInstaller --noconfirm --clean --windowed --onefile --name PicPin ^
  --icon picpin.ico --collect-all rapidocr main.py
if errorlevel 1 goto :eof

echo.
echo 构建完成：dist\PicPin.exe
echo.
pause