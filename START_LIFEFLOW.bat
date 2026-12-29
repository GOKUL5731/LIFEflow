@echo off
setlocal
cd /d "%~dp0"
echo Starting LIFEflow AI...
powershell -ExecutionPolicy Bypass -File .\run.ps1
if %ERRORLEVEL% neq 0 (
    echo.
    echo ----------------------------------------
    echo Something went wrong. Check the logs above.
    echo ----------------------------------------
    pause
)
