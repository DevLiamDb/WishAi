@echo off
setlocal
set "ROOT=%~dp0"

:: Detection automatique du virtualenv s'il existe
set "PYTHON_CMD=python"
if exist "%ROOT%.venv\Scripts\python.exe" (
    set "PYTHON_CMD=%ROOT%.venv\Scripts\python.exe"
)

"%PYTHON_CMD%" "%ROOT%scripts\wish_aide.py" --run %*
set "RC=%ERRORLEVEL%"
endlocal & exit /b %RC%
