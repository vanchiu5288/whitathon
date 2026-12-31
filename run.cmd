@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PY=%~dp0..\virtual_environment\.venvs\whitathon\Scripts\python.exe"
if not exist "%PY%" set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" (
    echo Missing Python environment. See README.txt.
    pause
    exit /b 1
)
"%PY%" -X utf8 launch.py %*
if errorlevel 1 (
    if "%~1"=="" pause
    exit /b 1
)
