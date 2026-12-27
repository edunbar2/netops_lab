@echo off
setlocal
cd /d "%~dp0..\.."
py -3 -m netops_labs.legacy_tk
if errorlevel 1 (
    echo.
    echo GUI exited with an error. Install/update dependencies with:
    echo py -3 -m pip install -r install/requirements.txt
    echo.
    pause
)
