@echo off
set "PROJECT_ROOT=D:\PixelTechScanner"
set "TEMP=D:\Temp"
set "TMP=D:\Temp"
set "PYTHONPYCACHEPREFIX=D:\PythonCache"
set "PIP_CACHE_DIR=D:\PythonCache\pip"
set "PLAYWRIGHT_BROWSERS_PATH=D:\Playwright\browsers"

cd /d "%PROJECT_ROOT%"

if "%~1"=="" (
    "%PROJECT_ROOT%\.venv\Scripts\python.exe" "%PROJECT_ROOT%\app\main.py"
) else (
    "%PROJECT_ROOT%\.venv\Scripts\python.exe" %*
)
