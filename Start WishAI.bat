@echo off
rem Double-clic pour ouvrir WishAI. La premiere fois, installe ce qui manque.
cd /d "%~dp0"
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=%~dp0.venv\Scripts\python.exe"

"%PY%" -c "import sys" >nul 2>&1
if errorlevel 1 (
    echo.
    echo   Python n'est pas installe.
    echo   Telecharge-le sur https://www.python.org/downloads/release/python-31210/
    echo   et coche "Add python.exe to PATH" pendant l'installation.
    echo.
    pause
    exit /b 1
)

"%PY%" -c "import torch, safetensors, psutil, gguf, onnx, onnxruntime, datasets; assert tuple(map(int, torch.__version__.split('+')[0].split('.')[:2])) >= (2, 10)" >nul 2>&1
if errorlevel 1 (
    echo.
    echo   Premiere fois : installation des composants. Cela peut prendre plusieurs minutes.
    echo.
    if not exist ".venv\Scripts\python.exe" "%PY%" -m venv .venv
    set "PY=%~dp0.venv\Scripts\python.exe"
)
"%PY%" -c "import torch, safetensors, psutil, gguf, onnx, onnxruntime, datasets; assert tuple(map(int, torch.__version__.split('+')[0].split('.')[:2])) >= (2, 10)" >nul 2>&1
if errorlevel 1 (
    "%PY%" src\require.py
    "%PY%" -c "import torch, safetensors, psutil, gguf, onnx, onnxruntime, datasets; assert tuple(map(int, torch.__version__.split('+')[0].split('.')[:2])) >= (2, 10)" >nul 2>&1
    if errorlevel 1 (
        echo.
        echo   L'installation a echoue. Le message ci-dessus explique pourquoi.
        pause
        exit /b 1
    )
)

set "WISHAI_PYTHON=%PY%"
if exist "app\target\release\wishai.exe" (
    start "" "app\target\release\wishai.exe"
) else (
    "%PY%" src\dashboard.py
)
