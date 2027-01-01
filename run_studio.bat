@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv .venv || exit /b 1
)
".venv\Scripts\python.exe" -c "import PySide6, cv2, onnxruntime, PIL" 2>nul || (
    ".venv\Scripts\python.exe" -m pip install -r requirements-studio.txt || exit /b 1
)
".venv\Scripts\python.exe" studio.py
