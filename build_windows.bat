@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

title بناء المُطَرِّس لويندوز
cd /d "%~dp0"

echo ========================================================
echo   Mutarris — Windows 64-bit Portable Builder
echo ========================================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in PATH.
    echo Please install Python 3.10 - 3.12 (64-bit) from https://www.python.org/
    pause
    exit /b 1
)

python --version
echo.

if not exist ".venv_win" (
    echo [1/4] Creating virtual environment .venv_win ...
    python -m venv .venv_win
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b 1
    )
) else (
    echo [1/4] Reusing existing .venv_win ...
)

call ".venv_win\Scripts\activate.bat"

echo [2/4] Installing dependencies and PyInstaller ...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller
if errorlevel 1 (
    echo [ERROR] Failed to install dependencies.
    pause
    exit /b 1
)

echo [2.5/4] Syncing Windows C++ runtime DLLs inside PyQt5\Qt5\bin ...
python -c "import os, shutil, PyQt5; qt_bin = os.path.join(os.path.dirname(PyQt5.__file__), 'Qt5', 'bin'); sys32 = os.path.join(os.environ.get('SystemRoot', r'C:\Windows'), 'System32'); [shutil.copy2(os.path.join(sys32, n), os.path.join(qt_bin, n)) for n in ('msvcp140.dll','msvcp140_1.dll','msvcp140_2.dll','vcruntime140.dll','vcruntime140_1.dll','concrt140.dll') if os.path.exists(os.path.join(sys32, n)) and os.path.exists(os.path.join(qt_bin, n))]; print('SYNCED_QT_BIN:', qt_bin)"

echo.
echo [3/4] Running PyInstaller (mutarris.spec) ...
set OMP_NUM_THREADS=1
pyinstaller --noconfirm --clean mutarris.spec
if errorlevel 1 (
    echo [ERROR] PyInstaller build failed.
    pause
    exit /b 1
)

echo.
echo [4/4] Copying models and fonts next to Mutarris.exe ...
if exist "models" (
    robocopy "models" "dist\Mutarris\models" /E /XF "test_*.png" /NFL /NDL /NJH /NJS /NC /NS
    if !errorlevel! geq 8 (
        echo [ERROR] Failed to copy models directory.
        pause
        exit /b 1
    )
)

if exist "fonts" (
    robocopy "fonts" "dist\Mutarris\fonts" /E /NFL /NDL /NJH /NJS /NC /NS
    if !errorlevel! geq 8 (
        echo [ERROR] Failed to copy fonts directory.
        pause
        exit /b 1
    )
)

echo.
echo ========================================================
echo   DONE! Portable build is ready at:
echo   dist\Mutarris\Mutarris.exe
echo ========================================================
pause
