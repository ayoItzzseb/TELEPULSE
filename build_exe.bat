@echo off
setlocal
cd /d "%~dp0"
py -3.11 -m pip install -r requirements-dev.txt
if errorlevel 1 exit /b 1
py -3.11 -m pytest -q
if errorlevel 1 exit /b 1
py -3.11 -m PyInstaller --noconfirm --clean --windowed --name TELEPULSE --icon assets\telepulse.ico --add-data "telepulse\theme.qss;telepulse" --collect-all keyring main.py
if errorlevel 1 exit /b 1
if not exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" (
  echo Inno Setup 6 was not found. Install it from https://jrsoftware.org/isinfo.php
  exit /b 2
)
"%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" installer.iss
if errorlevel 1 exit /b 1
echo Build completed: dist\TELEPULSE-Setup.exe
