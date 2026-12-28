@echo off
setlocal
cd /d "%~dp0"
echo Starting TuanMeoStudio Local Web Studio...
python run_studio.py
if errorlevel 1 (
    echo.
    echo [ERROR] Studio exited with an error. Press any key to close.
    pause >nul
)
endlocal
