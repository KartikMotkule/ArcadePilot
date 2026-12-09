@echo off
setlocal
cd /d "%~dp0"
call .venv\Scripts\activate.bat 2>nul
pyinstaller --noconfirm --windowed --name ArcadePilot --paths . main.py
echo Output: dist\ArcadePilot\ArcadePilot.exe
endlocal
