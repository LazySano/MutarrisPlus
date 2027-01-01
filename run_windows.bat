@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
if /I not "%~1"=="--classic" (
    call run_studio.bat
    exit /b
)

if not exist ".venv_win\Scripts\python.exe" (
    echo [INFO] Creating .venv_win and installing requirements ...
    python -m venv .venv_win
    call ".venv_win\Scripts\activate.bat"
    python -m pip install --upgrade pip
    python -m pip install -r requirements.txt
) else (
    call ".venv_win\Scripts\activate.bat"
)

start "" pythonw mutarris.py
