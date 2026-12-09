@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Creating virtual environment...
  py -3 -m venv .venv || python -m venv .venv
  if errorlevel 1 ( echo Python 3.11+ is required. & pause & exit /b 1 )
  call .venv\Scripts\activate.bat
  python -m pip install --upgrade pip
  pip install -r requirements.txt
  if errorlevel 1 ( echo Dependency install failed. & pause & exit /b 1 )
) else (
  call .venv\Scripts\activate.bat
)
python main.py %*
if errorlevel 1 pause
endlocal
